import csv
from datetime import date
from pathlib import Path

from lumus_historical_universe.sources import ingest_wikipedia


WIKIPEDIA_FIXTURE_HTML = """
<html><body>
<table class="wikitable sortable">
<tr><th>Symbol</th><th>Security</th><th>GICS Sector</th><th>GICS Sub-Industry</th></tr>
<tr><td>BRK.B</td><td>Berkshire Hathaway</td><td>Financials</td><td>Multi-Sector Holdings</td></tr>
</table>
<table class="wikitable">
<tr><th rowspan="2">Effective Date</th><th colspan="2">Added</th><th colspan="2">Removed</th><th rowspan="2">Reason</th></tr>
<tr><th>Ticker</th><th>Security</th><th>Ticker</th><th>Security</th></tr>
<tr><td>May 7, 2026</td><td>VEEV</td><td>Veeva Systems</td><td>CTRA</td><td>Coterra Energy</td><td>Acquisition.</td></tr>
<tr><td>March 23, 2026</td><td>VRT</td><td>Vertiv</td><td>MTCH</td><td>Match Group</td><td>Market capitalization change.</td></tr>
</table>
</body></html>
"""


def test_ingest_wikipedia_selected_changes_non_empty(tmp_path: Path):
    result = ingest_wikipedia(
        root=tmp_path,
        access_date=date(2026, 6, 2),
        html_text=WIKIPEDIA_FIXTURE_HTML,
        use_seed_fallback=False,
    )
    assert result["change_count"] == 2
    changes_path = tmp_path / "data" / "processed" / "membership_changes.csv"
    with changes_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) > 0
    assert rows[0]["effective_date"] == "2026-05-07"
    assert rows[0]["added_ticker"] == "VEEV"
    assert rows[0]["added_security"] == "Veeva Systems"
    assert rows[0]["removed_ticker"] == "CTRA"
    assert rows[0]["removed_security"] == "Coterra Energy"
    assert rows[0]["reason"] == "Acquisition."
    diagnostics = (tmp_path / "artifacts" / "wikipedia_table_diagnostics.csv").read_text(encoding="utf-8")
    assert "selected_changes" in diagnostics
