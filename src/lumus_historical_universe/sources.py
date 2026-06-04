"""Public-source ingestion for S&P 500 constituents and change events.

The implementation intentionally uses only the Python standard library so the
engine can bootstrap in minimal environments.  It records source limitations,
HTML table diagnostics, and a failed-quality marker whenever selected component
changes cannot be extracted.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
import csv
import json
import re
import urllib.request

from .normalize import normalize_ticker, parse_date

WIKIPEDIA_SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
TODAY = date(2026, 6, 2)

BASE_COLUMNS = [
    "anchor_date", "ticker", "security", "gics_sector", "gics_sub_industry",
    "source", "source_url", "verified_at", "original_ticker", "normalized_ticker",
]
CHANGE_COLUMNS = [
    "effective_date", "added_ticker", "added_security", "removed_ticker",
    "removed_security", "reason", "source", "source_url", "verified_at",
    "confidence", "notes", "added_original_ticker", "removed_original_ticker",
]
SOURCE_COLUMNS = [
    "source_name", "url", "access_date", "license_terms_uncertainty",
    "fields_extracted", "known_limitations",
]
TABLE_DIAGNOSTIC_COLUMNS = [
    "table_index", "row_count", "max_column_count", "header_preview", "matched_role", "notes",
]


class TableParser(HTMLParser):
    """Extract wikitable cells and expand simple row/column spans.

    Wikipedia's selected-changes table uses multi-row headers and can use
    rowspans for repeated effective dates. Expanding spans here makes downstream
    parsing deterministic without relying on pandas/lxml.
    """

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._in_table = False
        self._rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._cell_attrs: dict[str, str | None] = {}
        self._pending_rowspans: dict[int, tuple[str, int]] = {}
        self._col_index = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = dict(attrs)
        if tag == "table":
            self._in_table = "wikitable" in (attrs_dict.get("class") or "")
            self._rows = []
            self._pending_rowspans = {}
        elif self._in_table and tag == "tr":
            self._row = []
            self._col_index = 0
        elif self._in_table and tag in {"td", "th"}:
            self._cell = []
            self._cell_attrs = attrs_dict

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def _apply_pending_before_cell(self) -> None:
        assert self._row is not None
        while self._col_index in self._pending_rowspans:
            text, remaining = self._pending_rowspans[self._col_index]
            self._row.append(text)
            if remaining <= 1:
                del self._pending_rowspans[self._col_index]
            else:
                self._pending_rowspans[self._col_index] = (text, remaining - 1)
            self._col_index += 1

    def handle_endtag(self, tag: str) -> None:
        if self._in_table and tag in {"td", "th"} and self._cell is not None:
            if self._row is None:
                return
            self._apply_pending_before_cell()
            text = re.sub(r"\s+", " ", "".join(self._cell)).strip()
            colspan = int(self._cell_attrs.get("colspan") or 1)
            rowspan = int(self._cell_attrs.get("rowspan") or 1)
            for offset in range(colspan):
                self._row.append(text)
                if rowspan > 1:
                    self._pending_rowspans[self._col_index + offset] = (text, rowspan - 1)
            self._col_index += colspan
            self._cell = None
            self._cell_attrs = {}
        elif self._in_table and tag == "tr":
            if self._row is not None:
                while self._col_index in self._pending_rowspans:
                    self._apply_pending_before_cell()
                if any(cell for cell in self._row):
                    self._rows.append(self._row)
            self._row = None
        elif tag == "table" and self._in_table:
            self.tables.append(self._rows)
            self._in_table = False


@dataclass(frozen=True)
class SourceRecord:
    source_name: str
    url: str
    access_date: str
    license_terms_uncertainty: str
    fields_extracted: str
    known_limitations: str


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def fetch_url(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "lumus-historical-universe/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as response:  # nosec - public configured URL
        return response.read().decode("utf-8", errors="replace")


def _normalize_header_text(row: list[str]) -> list[str]:
    return [re.sub(r"\s+", " ", cell).strip().lower() for cell in row]


def _classify_table(table: list[list[str]]) -> str:
    if not table:
        return ""
    first_rows = [cell for row in table[:3] for cell in _normalize_header_text(row)]
    first_text = "|".join(first_rows)
    if "symbol" in first_rows and "security" in first_rows and "gics sector" in first_rows:
        return "base_constituents"
    if "effective date" in first_text and "added" in first_text and "removed" in first_text and "reason" in first_text:
        return "selected_changes"
    return ""


def _find_tables(html: str) -> tuple[list[list[str]], list[list[str]], list[dict[str, str]]]:
    parser = TableParser()
    parser.feed(html)
    base: list[list[str]] = []
    changes: list[list[str]] = []
    diagnostics: list[dict[str, str]] = []
    for idx, table in enumerate(parser.tables):
        role = _classify_table(table)
        if role == "base_constituents":
            base = table
        elif role == "selected_changes":
            changes = table
        diagnostics.append({
            "table_index": str(idx),
            "row_count": str(max(len(table) - 1, 0)),
            "max_column_count": str(max((len(row) for row in table), default=0)),
            "header_preview": " / ".join(" | ".join(row[:8]) for row in table[:2])[:500],
            "matched_role": role or "unmatched",
            "notes": "selected changes candidate" if role == "selected_changes" else "",
        })
    return base, changes, diagnostics


def _write_csv(path: Path, columns: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _month_date_to_iso(value: str) -> str:
    value = re.sub(r"\[[^\]]+\]", "", value).strip()
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%Y-%m-%d"):
        try:
            from datetime import datetime
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return parse_date(value[:10]).isoformat()


def _looks_like_ticker(value: str) -> bool:
    ticker = normalize_ticker(value)
    return bool(ticker and re.fullmatch(r"[A-Z][A-Z0-9-]{0,5}", ticker))


def _parse_base_rows(base_table: list[list[str]], access: date) -> list[dict[str, str]]:
    if not base_table:
        return []
    header = {name.lower(): idx for idx, name in enumerate(base_table[0])}
    rows: list[dict[str, str]] = []
    for row in base_table[1:]:
        original = row[header.get("symbol", 0)] if row else ""
        ticker = normalize_ticker(original)
        if not ticker:
            continue
        rows.append({
            "anchor_date": access.isoformat(),
            "ticker": ticker,
            "security": row[header.get("security", 1)] if len(row) > 1 else "",
            "gics_sector": row[header.get("gics sector", 2)] if len(row) > 2 else "",
            "gics_sub_industry": row[header.get("gics sub-industry", 3)] if len(row) > 3 else "",
            "source": "Wikipedia current S&P 500 constituents",
            "source_url": WIKIPEDIA_SP500_URL,
            "verified_at": access.isoformat(),
            "original_ticker": original,
            "normalized_ticker": ticker,
        })
    return rows


def _parse_change_rows(changes_table: list[list[str]], access: date) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    last_effective = ""
    for row in changes_table:
        if not row:
            continue
        first = row[0].strip()
        if first.lower() in {"effective date", "ticker"} or first.lower().startswith("effective"):
            continue
        try:
            effective = _month_date_to_iso(first) if first else last_effective
        except Exception:
            continue
        last_effective = effective
        cells = row[1:]
        if len(cells) < 5:
            cells = cells + [""] * (5 - len(cells))
        added_original, added_name, removed_original, removed_name, reason = cells[:5]
        # Some rows have blank added/removed sides due to spin-offs/index-size changes.
        if not (_looks_like_ticker(added_original) or _looks_like_ticker(removed_original)):
            continue
        rows.append({
            "effective_date": effective,
            "added_ticker": normalize_ticker(added_original),
            "added_security": added_name,
            "removed_ticker": normalize_ticker(removed_original),
            "removed_security": removed_name,
            "reason": reason,
            "source": "Wikipedia selected S&P 500 component changes",
            "source_url": WIKIPEDIA_SP500_URL,
            "verified_at": access.isoformat(),
            "confidence": "medium",
            "notes": "Wikipedia selected changes table; verify against official S&P notices where available.",
            "added_original_ticker": added_original,
            "removed_original_ticker": removed_original,
        })
    return rows


def _load_seed_changes(root: Path) -> list[dict[str, str]]:
    seed_path = root / "data" / "raw" / "wikipedia_selected_changes_seed.csv"
    rows = _read_csv(seed_path)
    normalized_rows: list[dict[str, str]] = []
    for row in rows:
        normalized = {column: row.get(column, "") for column in CHANGE_COLUMNS}
        normalized["added_ticker"] = normalize_ticker(normalized["added_ticker"])
        normalized["removed_ticker"] = normalize_ticker(normalized["removed_ticker"])
        normalized_rows.append(normalized)
    return normalized_rows


def _write_build_quality(root: Path, change_rows: list[dict[str, str]], limitation: str) -> None:
    status = "ok" if change_rows else "failed_quality"
    dates = sorted(row["effective_date"] for row in change_rows if row.get("effective_date"))
    payload = {
        "status": status,
        "membership_change_count": len(change_rows),
        "oldest_effective_date": dates[0] if dates else "",
        "latest_effective_date": dates[-1] if dates else "",
        "notes": limitation if limitation else "Selected changes extracted.",
    }
    path = root / "artifacts" / "build_quality.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def ingest_wikipedia(
    root: Path | None = None,
    access_date: date | None = None,
    html_text: str | None = None,
    use_seed_fallback: bool = True,
) -> dict[str, Path | str | int]:
    """Fetch Wikipedia current constituents and selected changes.

    Returns paths to processed artifacts. If live fetch or table parsing fails,
    table diagnostics are written. A bundled Wikipedia selected-changes seed is
    used only as an explicit, limitation-marked fallback so
    ``membership_changes.csv`` is not a header-only pseudo-artifact.
    """
    root = root or project_root()
    access = access_date or TODAY
    raw_path = root / "data" / "raw" / "wikipedia_sp500_companies.html"
    base_path = root / "data" / "processed" / "base_constituents.csv"
    changes_path = root / "data" / "processed" / "membership_changes.csv"
    sources_path = root / "artifacts" / "source_manifest.csv"
    diagnostics_path = root / "artifacts" / "wikipedia_table_diagnostics.csv"
    limitation_parts: list[str] = []

    base_rows: list[dict[str, str]] = []
    change_rows: list[dict[str, str]] = []
    diagnostics: list[dict[str, str]] = []
    try:
        html = html_text if html_text is not None else fetch_url(WIKIPEDIA_SP500_URL)
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(html, encoding="utf-8")
        base_table, changes_table, diagnostics = _find_tables(html)
        if not base_table:
            limitation_parts.append("could not locate current constituents table")
        else:
            base_rows = _parse_base_rows(base_table, access)
        if not changes_table:
            limitation_parts.append("could not locate selected component changes table; see artifacts/wikipedia_table_diagnostics.csv")
        else:
            change_rows = _parse_change_rows(changes_table, access)
            if not change_rows:
                limitation_parts.append("selected component changes table was located but parsed to zero events; see artifacts/wikipedia_table_diagnostics.csv")
    except Exception as exc:  # intentionally records limitation rather than hiding missing data
        limitation_parts.append(f"Source fetch/parse failed: {exc}")

    if not change_rows and use_seed_fallback:
        seed_rows = _load_seed_changes(root)
        if seed_rows:
            change_rows = seed_rows
            limitation_parts.append(
                "Live Wikipedia selected-change extraction unavailable; used bundled Wikipedia selected-changes seed."
            )

    if not diagnostics:
        diagnostics = [{
            "table_index": "",
            "row_count": "0",
            "max_column_count": "0",
            "header_preview": "",
            "matched_role": "unavailable",
            "notes": "; ".join(limitation_parts) or "no diagnostics available",
        }]

    _write_csv(base_path, BASE_COLUMNS, base_rows)
    _write_csv(changes_path, CHANGE_COLUMNS, change_rows)
    _write_csv(diagnostics_path, TABLE_DIAGNOSTIC_COLUMNS, diagnostics)
    limitation = "; ".join(limitation_parts) or "Public wiki data can be incomplete, edited retroactively, and is not an official S&P point-in-time feed."
    source = SourceRecord(
        source_name="Wikipedia List of S&P 500 companies",
        url=WIKIPEDIA_SP500_URL,
        access_date=access.isoformat(),
        license_terms_uncertainty="Wikipedia content license applies; downstream commercial use should review current Wikimedia terms.",
        fields_extracted="Current symbol/security/GICS fields; selected additions/removals table when available; bundled selected-change seed if live fetch is unavailable.",
        known_limitations=limitation,
    )
    _write_csv(sources_path, SOURCE_COLUMNS, [asdict(source)])
    _write_build_quality(root, change_rows, limitation)
    if not change_rows:
        print("warning: membership_changes.csv contains zero events; build_quality status=failed_quality")
        print(f"warning: table diagnostics written to {diagnostics_path}")
    return {
        "base": base_path,
        "changes": changes_path,
        "sources": sources_path,
        "diagnostics": diagnostics_path,
        "limitation": limitation,
        "change_count": len(change_rows),
    }
