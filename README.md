# L.U.M.U.S.-8 Historical Universe Engine

This repository builds a reusable historical S&P 500 membership reconstruction layer for L.U.M.U.S.-8. It is not a backtest engine and it does not change any alpha logic.

The core question is:

> Given a date `t`, which S&P 500 constituents would have been available at that time?

The Phase 1 implementation focuses on public-source, best-effort S&P 500 membership reconstruction using an anchor constituent list plus selected component changes.

## Repository Layout

```text
data/raw/          Raw fetched public-source files
data/interim/      Reserved for intermediate source-normalization outputs
data/processed/    Base constituents, normalized changes, reconstructed memberships
artifacts/         Source manifests and reconstruction quality CSVs
reports/           Markdown validation and methodology reports
src/               Python package
tests/             Minimal unit tests
```

## Data Sources and Transparency

The source ingestion layer attempts to fetch the public Wikipedia `List of S&P 500 companies` page and extracts:

- current S&P 500 constituent rows;
- selected additions/removals table rows;
- source metadata and limitations;
- HTML table diagnostics showing which `wikitable` index matched the selected-changes table.

Every source is recorded in `artifacts/source_manifest.csv` with source name, URL, access date, license/terms uncertainty, fields extracted, and known limitations. Table discovery is recorded in `artifacts/wikipedia_table_diagnostics.csv`. If the public source cannot be accessed, the engine uses the bundled Wikipedia selected-changes seed for `membership_changes.csv`, records that fallback, and marks other unavailable artifacts honestly; a header-only `membership_changes.csv` is explicitly failed quality, not a deliverable.

## Processed Outputs

The build pipeline writes:

- `data/processed/base_constituents.csv`
- `data/processed/membership_changes.csv`
- `data/processed/historical_constituents_daily.csv`
- `artifacts/reconstruction_quality.csv`
- `artifacts/build_quality.json`
- `artifacts/wikipedia_table_diagnostics.csv`
- `reports/reconstruction_validation.md`
- `reports/historical_membership_engine_report.md`

## Python API

```python
from lumus_historical_universe.reconstruct import get_sp500_members
from lumus_historical_universe.reconstruct import reconstruct_sp500_history

members = get_sp500_members("2018-12-31")
quality_rows = reconstruct_sp500_history("2010-01-01", "2026-06-02")
```

`get_sp500_members(date)` accepts `YYYY-MM-DD`, returns normalized tickers, raises a clear error for unsupported dates, and warns when source coverage or reconstruction quality is low.

## CLI

```bash
python -m lumus_historical_universe.cli build --start 2010-01-01 --end 2026-06-02
python -m lumus_historical_universe.cli members --date 2018-12-31
python -m lumus_historical_universe.cli validate
```

## L.U.M.U.S.-8 Integration Guidance

L.U.M.U.S.-8 should request a point-in-time universe for every rebalance date:

```python
from lumus_historical_universe.reconstruct import get_sp500_members

universe = get_sp500_members(rebalance_date)
```

Do **not** load the current S&P 500 list once and apply it to all historical dates. This engine only partially addresses membership survivorship bias. It does not by itself solve delisting returns, survivorship in price data, missing historical ticker histories, or corporate-action return handling.

## Reconstruction Method

The default method is anchor + reverse changes. The build first requires a non-empty selected-change event list; if the live Wikipedia table is inaccessible, the bundled Wikipedia seed keeps the change artifact non-empty while clearly recording the limitation:

1. Freeze an anchor constituent list from the current public source.
2. Normalize public selected additions/removals.
3. For a requested date before the anchor, reverse all known changes effective after that date.
4. Mark quality as low/review when counts are outside the expected range, duplicates appear, or coverage is missing.

## Known Limitations

- Wikipedia is public and reproducible but not an official point-in-time S&P Dow Jones Indices feed.
- The selected changes table may be incomplete and may be edited retroactively.
- Confidence differs by period and should be reviewed in the generated reports.
- CRSP/Compustat/Norgate/Bloomberg/FactSet-level accuracy is not expected in this Phase 1 public-source engine.

## Testing

```bash
python -m pytest
```
