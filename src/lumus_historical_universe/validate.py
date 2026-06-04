"""Validation checks and markdown reports for reconstructed membership."""

from __future__ import annotations

from pathlib import Path
import csv

from .normalize import parse_date, ticker_is_normalized
from .reconstruct import get_sp500_members, EXPECTED_COUNT, QUALITY_COLUMNS
from .sources import CHANGE_COLUMNS, project_root

SPOT_CHECK_DATES = ["2010-01-04", "2015-01-02", "2020-03-23", "2022-01-03", "2024-01-02", "2026-06-02"]


def _read_changes(root: Path) -> list[dict[str, str]]:
    path = root / "data" / "processed" / "membership_changes.csv"
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _change_event_summary(changes: list[dict[str, str]]) -> dict[str, str | int]:
    dates = sorted(row["effective_date"] for row in changes if row.get("effective_date"))
    since_2010 = [row for row in changes if row.get("effective_date") and parse_date(row["effective_date"]) >= parse_date("2010-01-01")]
    quality = "ok" if len(since_2010) > 0 else "failed_quality"
    notes = "Selected-change events are present." if quality == "ok" else "membership_changes.csv has no 2010+ selected-change events; this is not a usable reconstruction artifact."
    return {
        "count": len(changes),
        "count_since_2010": len(since_2010),
        "oldest": dates[0] if dates else "",
        "latest": dates[-1] if dates else "",
        "quality": quality,
        "notes": notes,
    }


def validate_reconstruction(root: Path | None = None) -> list[dict[str, object]]:
    """Run validation spot checks and write quality/markdown reports."""
    root = root or project_root()
    changes = _read_changes(root)
    change_summary = _change_event_summary(changes)
    rows: list[dict[str, object]] = []
    report_lines = [
        "# S&P 500 Reconstruction Validation",
        "",
        "This report validates point-in-time membership reconstruction using public-source artifacts.",
        "",
        "## Change Event Coverage",
        "",
        f"- Change events in `membership_changes.csv`: {change_summary['count']}",
        f"- Change events with `effective_date >= 2010-01-01`: {change_summary['count_since_2010']}",
        f"- Oldest `effective_date`: {change_summary['oldest'] or 'unavailable'}",
        f"- Latest `effective_date`: {change_summary['latest'] or 'unavailable'}",
        f"- Change-event quality: {change_summary['quality']}",
        f"- Notes: {change_summary['notes']}",
        "",
    ]
    if change_summary["quality"] == "failed_quality":
        report_lines.extend([
            "**Failed quality:** a header-only `membership_changes.csv` is not accepted as a deliverable.",
            "Inspect `artifacts/wikipedia_table_diagnostics.csv` and `artifacts/source_manifest.csv` for the root cause.",
            "",
        ])
    report_lines.extend([
        "## Spot Checks",
        "",
        "| Date | Count | Duplicates | Normalized | Flag | Notes |",
        "|---|---:|---:|---|---|---|",
    ])
    for value in SPOT_CHECK_DATES:
        try:
            members = get_sp500_members(value, root=root, warn_on_low_quality=False)
            duplicates = len(members) - len(set(members))
            normalized = all(ticker_is_normalized(t) for t in members)
            count = len(set(members))
            if duplicates:
                flag = "review"
                notes = "Duplicate reconstructed tickers."
            elif not normalized:
                flag = "review"
                notes = "Ticker normalization inconsistency."
            elif 490 <= count <= 510:
                flag = "ok"
                notes = "Approximate constituent count is in range."
            else:
                flag = "review"
                notes = "Approximate constituent count is outside expected range."
            rows.append({
                "date": value,
                "constituent_count": count,
                "expected_count": EXPECTED_COUNT,
                "missing_count": max(EXPECTED_COUNT - count, 0),
                "duplicate_count": duplicates,
                "source_coverage": "spot_check",
                "quality_flag": flag,
                "notes": notes,
            })
            report_lines.append(f"| {value} | {count} | {duplicates} | {normalized} | {flag} | {notes} |")
        except Exception as exc:
            rows.append({
                "date": value,
                "constituent_count": 0,
                "expected_count": EXPECTED_COUNT,
                "missing_count": EXPECTED_COUNT,
                "duplicate_count": 0,
                "source_coverage": "unavailable",
                "quality_flag": "low",
                "notes": str(exc),
            })
            report_lines.append(f"| {value} | 0 | 0 | False | low | {exc} |")
    path = root / "artifacts" / "reconstruction_quality.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=QUALITY_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    report_lines.extend([
        "",
        "## Interpretation",
        "",
        "`ok` means basic mechanical checks passed. It does not imply CRSP/Compustat/Norgate-level point-in-time accuracy.",
    ])
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "reconstruction_validation.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    return rows


def write_engine_report(root: Path | None = None) -> Path:
    """Write the required human-readable engine report."""
    root = root or project_root()
    summary = _change_event_summary(_read_changes(root))
    path = root / "reports" / "historical_membership_engine_report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# L.U.M.U.S.-8 Historical Membership Engine Report\n\n"
        "## Sources Used\n"
        "- Wikipedia `List of S&P 500 companies`: current constituent table and selected component changes table when reachable.\n"
        "- `data/raw/wikipedia_selected_changes_seed.csv`: bundled Wikipedia selected-change seed used only when live source access is blocked.\n"
        "- Source metadata is recorded in `artifacts/source_manifest.csv`; table-discovery details are recorded in `artifacts/wikipedia_table_diagnostics.csv`.\n\n"
        "## Supported Date Range\n"
        "- Phase 1 API guardrail: 2010-01-01 through the frozen anchor date in `base_constituents.csv`.\n"
        "- Dates before the first available change event are marked low quality.\n\n"
        "## Reconstruction Method\n"
        "Anchor + reverse changes: start from the anchor constituent list, then reverse every known addition/removal after the requested date.\n\n"
        "## Change Event Coverage\n"
        f"- Event count: {summary['count']}\n"
        f"- 2010+ event count: {summary['count_since_2010']}\n"
        f"- Oldest effective date: {summary['oldest'] or 'unavailable'}\n"
        f"- Latest effective date: {summary['latest'] or 'unavailable'}\n"
        f"- Quality: {summary['quality']}\n"
        f"- Notes: {summary['notes']}\n\n"
        "## Known Limitations\n"
        "- Public Wikipedia data is not an official point-in-time S&P feed.\n"
        "- Selected changes can be incomplete and may be edited retroactively.\n"
        "- A bundled seed is a reproducibility fallback, not a substitute for a full official constituent-change feed.\n"
        "- This engine does not solve delisting returns, stale price histories, corporate-action return treatment, or missing historical prices.\n\n"
        "## Confidence by Period\n"
        "- 2010-present: medium only when the selected-change table is available and validation counts remain near 500.\n"
        "- Earlier than available change history: low.\n"
        "- Source-fetch failure plus bundled-seed fallback: limited/medium for events represented in the seed, low for full-history reconstruction.\n\n"
        "## Validation Results\n"
        "See `reports/reconstruction_validation.md` and `artifacts/reconstruction_quality.csv`.\n\n"
        "## L.U.M.U.S.-8 API Usage\n"
        "```python\nfrom lumus_historical_universe.reconstruct import get_sp500_members\n\nuniverse = get_sp500_members(rebalance_date)\n```\n"
        "Request membership for each rebalance date; do not apply a single current list to all historical dates.\n\n"
        "## Remaining Survivorship-Bias Risks\n"
        "Membership reconstruction reduces one form of survivorship bias, but does not provide dead-company price data or delisting returns.\n\n"
        "## Japanese Equities Recommendation\n"
        "Phase 2 should investigate TOPIX/Nikkei public constituent histories, exchange notices, and paid point-in-time datasets before using any current-only Japan universe.\n",
        encoding="utf-8",
    )
    return path
