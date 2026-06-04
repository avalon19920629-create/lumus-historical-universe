from pathlib import Path

from lumus_historical_universe.validate import validate_reconstruction, write_engine_report
from tests.test_reconstruct import write_fixture


def test_validate_writes_reports(tmp_path: Path):
    write_fixture(tmp_path)
    rows = validate_reconstruction(root=tmp_path)
    assert rows
    assert (tmp_path / "reports" / "reconstruction_validation.md").exists()
    assert (tmp_path / "artifacts" / "reconstruction_quality.csv").exists()
    report = write_engine_report(root=tmp_path)
    assert report.exists()
