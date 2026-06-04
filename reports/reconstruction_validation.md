# S&P 500 Reconstruction Validation

This report validates point-in-time membership reconstruction using public-source artifacts.

## Change Event Coverage

- Change events in `membership_changes.csv`: 42
- Change events with `effective_date >= 2010-01-01`: 42
- Oldest `effective_date`: 2020-05-22
- Latest `effective_date`: 2026-05-07
- Change-event quality: ok
- Notes: Selected-change events are present.

## Spot Checks

| Date | Count | Duplicates | Normalized | Flag | Notes |
|---|---:|---:|---|---|---|
| 2010-01-04 | 0 | 0 | False | low | No base constituents are available. Run the build command in an environment that can access public source data, or provide data/processed/base_constituents.csv. |
| 2015-01-02 | 0 | 0 | False | low | No base constituents are available. Run the build command in an environment that can access public source data, or provide data/processed/base_constituents.csv. |
| 2020-03-23 | 0 | 0 | False | low | No base constituents are available. Run the build command in an environment that can access public source data, or provide data/processed/base_constituents.csv. |
| 2022-01-03 | 0 | 0 | False | low | No base constituents are available. Run the build command in an environment that can access public source data, or provide data/processed/base_constituents.csv. |
| 2024-01-02 | 0 | 0 | False | low | No base constituents are available. Run the build command in an environment that can access public source data, or provide data/processed/base_constituents.csv. |
| 2026-06-02 | 0 | 0 | False | low | No base constituents are available. Run the build command in an environment that can access public source data, or provide data/processed/base_constituents.csv. |

## Interpretation

`ok` means basic mechanical checks passed. It does not imply CRSP/Compustat/Norgate-level point-in-time accuracy.
