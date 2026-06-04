from lumus_historical_universe.normalize import normalize_ticker, parse_date, ticker_is_normalized


def test_ticker_normalization_examples():
    assert normalize_ticker("BRK.B") == "BRK-B"
    assert normalize_ticker("bf.b") == "BF-B"
    assert normalize_ticker("") == ""


def test_date_parsing_requires_iso():
    assert parse_date("2018-12-31").isoformat() == "2018-12-31"
    try:
        parse_date("2018/12/31")
    except ValueError as exc:
        assert "YYYY-MM-DD" in str(exc)
    else:
        raise AssertionError("non-ISO date should fail")


def test_ticker_is_normalized():
    assert ticker_is_normalized("BRK-B")
    assert not ticker_is_normalized("BRK.B")
