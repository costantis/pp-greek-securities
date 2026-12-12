from datetime import date

import pytest

from src.collect_borsa_italiana import extract_quotes


@pytest.fixture
def history_payload():
    return {
        "transco": {"code": "IT0005583486", "exchCode": "XMIL"},
        "history": {
            "historyDt": [
                {"dt": "20261209", "openPx": 100.8, "closePx": 100.94, "lastPx": 100.93},
                {"dt": "20261210", "openPx": 100.9, "closePx": 100.94, "lastPx": 101.03},
                {"dt": "20261211", "openPx": 100.82, "closePx": 101.03, "lastPx": 101.03},
                {"dt": "20261212", "openPx": 101.03, "closePx": 101.10, "lastPx": 101.10},
            ]
        },
    }


def test_extracts_close_prices_for_exact_isin_and_date_window(history_payload):
    assert extract_quotes(
        history_payload, "IT0005583486", date(2026, 12, 10), date(2026, 12, 11)
    ) == [
        {"date": "2026-12-10", "close": 100.94},
        {"date": "2026-12-11", "close": 101.03},
    ]


def test_rejects_unexpected_instrument(history_payload):
    with pytest.raises(ValueError, match="unexpected instrument"):
        extract_quotes(
            history_payload, "IT0005421703", date(2026, 12, 1), date(2026, 12, 11)
        )


def test_ignores_missing_or_non_positive_close():
    payload = {
        "transco": {"code": "IT0005421703"},
        "history": {
            "historyDt": [
                {"dt": "20261210", "closePx": None},
                {"dt": "20261211", "closePx": 0},
            ]
        },
    }
    assert extract_quotes(
        payload, "IT0005421703", date(2026, 12, 1), date(2026, 12, 11)
    ) == []


def test_rejects_duplicate_dates():
    payload = {
        "transco": {"code": "IT0005421703"},
        "history": {
            "historyDt": [
                {"dt": "20261211", "closePx": 99.1},
                {"dt": "20261211", "closePx": 99.2},
            ]
        },
    }
    with pytest.raises(ValueError, match="Duplicate"):
        extract_quotes(
            payload, "IT0005421703", date(2026, 12, 1), date(2026, 12, 11)
        )
