import csv
from pathlib import Path

import pytest

from lumus_historical_universe.reconstruct import get_sp500_members, reconstruct_sp500_history


def write_fixture(root: Path):
    processed = root / "data" / "processed"
    processed.mkdir(parents=True)
    with (processed / "base_constituents.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["anchor_date", "ticker", "security", "gics_sector", "gics_sub_industry", "source", "source_url", "verified_at", "original_ticker", "normalized_ticker"])
        writer.writeheader()
        for i in range(503):
            ticker = f"T{i:03d}"
            writer.writerow({"anchor_date": "2026-06-02", "ticker": ticker, "security": ticker, "gics_sector": "", "gics_sub_industry": "", "source": "fixture", "source_url": "", "verified_at": "2026-06-02", "original_ticker": ticker, "normalized_ticker": ticker})
    with (processed / "membership_changes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["effective_date", "added_ticker", "added_security", "removed_ticker", "removed_security", "reason", "source", "source_url", "verified_at", "confidence", "notes", "added_original_ticker", "removed_original_ticker"])
        writer.writeheader()
        writer.writerow({"effective_date": "2020-01-15", "added_ticker": "T502", "added_security": "T502", "removed_ticker": "OLD", "removed_security": "Old Co", "reason": "fixture", "source": "fixture", "source_url": "", "verified_at": "2026-06-02", "confidence": "high", "notes": "", "added_original_ticker": "T502", "removed_original_ticker": "OLD"})


def test_get_sp500_members_reverses_changes(tmp_path):
    write_fixture(tmp_path)
    members = get_sp500_members("2019-12-31", root=tmp_path, warn_on_low_quality=False)
    assert "T502" not in members
    assert "OLD" in members
    assert len(members) == 503
    assert len(members) == len(set(members))


def test_get_sp500_members_unsupported_dates(tmp_path):
    write_fixture(tmp_path)
    with pytest.raises(ValueError, match="earliest supported"):
        get_sp500_members("2009-12-31", root=tmp_path)
    with pytest.raises(ValueError, match="latest anchor"):
        get_sp500_members("2026-06-03", root=tmp_path)


def test_reconstruct_sp500_history_writes_daily_table(tmp_path):
    write_fixture(tmp_path)
    quality = reconstruct_sp500_history("2020-01-14", "2020-01-15", root=tmp_path)
    assert len(quality) == 2
    assert (tmp_path / "data" / "processed" / "historical_constituents_daily.csv").exists()
    assert (tmp_path / "artifacts" / "reconstruction_quality.csv").exists()
