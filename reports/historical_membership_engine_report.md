# L.U.M.U.S.-8 Historical Membership Engine Report

## Sources Used
- Wikipedia `List of S&P 500 companies`: current constituent table and selected component changes table when reachable.
- `data/raw/wikipedia_selected_changes_seed.csv`: bundled Wikipedia selected-change seed used only when live source access is blocked.
- Source metadata is recorded in `artifacts/source_manifest.csv`; table-discovery details are recorded in `artifacts/wikipedia_table_diagnostics.csv`.

## Supported Date Range
- Phase 1 API guardrail: 2010-01-01 through the frozen anchor date in `base_constituents.csv`.
- Dates before the first available change event are marked low quality.

## Reconstruction Method
Anchor + reverse changes: start from the anchor constituent list, then reverse every known addition/removal after the requested date.

## Change Event Coverage
- Event count: 42
- 2010+ event count: 42
- Oldest effective date: 2020-05-22
- Latest effective date: 2026-05-07
- Quality: ok
- Notes: Selected-change events are present.

## Known Limitations
- Public Wikipedia data is not an official point-in-time S&P feed.
- Selected changes can be incomplete and may be edited retroactively.
- A bundled seed is a reproducibility fallback, not a substitute for a full official constituent-change feed.
- This engine does not solve delisting returns, stale price histories, corporate-action return treatment, or missing historical prices.

## Confidence by Period
- 2010-present: medium only when the selected-change table is available and validation counts remain near 500.
- Earlier than available change history: low.
- Source-fetch failure plus bundled-seed fallback: limited/medium for events represented in the seed, low for full-history reconstruction.

## Validation Results
See `reports/reconstruction_validation.md` and `artifacts/reconstruction_quality.csv`.

## L.U.M.U.S.-8 API Usage
```python
from lumus_historical_universe.reconstruct import get_sp500_members

universe = get_sp500_members(rebalance_date)
```
Request membership for each rebalance date; do not apply a single current list to all historical dates.

## Remaining Survivorship-Bias Risks
Membership reconstruction reduces one form of survivorship bias, but does not provide dead-company price data or delisting returns.

## Japanese Equities Recommendation
Phase 2 should investigate TOPIX/Nikkei public constituent histories, exchange notices, and paid point-in-time datasets before using any current-only Japan universe.
