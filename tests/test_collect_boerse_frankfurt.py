from datetime import date, datetime, timezone
import hashlib
from urllib.parse import urlencode

import pytest

from src.collect_boerse_frankfurt import (
    API_SALT,
    BASE_URL,
    build_request,
    extract_quotes,
)


@pytest.fixture
def history_payload():
    return {
        "data": [
            {"date": "2026-12-09", "close": 1.60, "isin": "XS2800678224", "mic": "XFRA"},
            {"date": "2026-12-10T00:00:00", "close": 1.30, "isin": "XS2800678224", "mic": "XFRA"},
            {"date": "2026-12-11", "close": 1.25, "isin": "XS2800678224", "mic": "XFRA"},
            {"date": "2026-12-12", "close": 1.40, "isin": "XS2800678224", "mic": "XFRA"},
        ]
    }


def test_extracts_frankfurt_daily_closes_for_exact_window(history_payload):
    assert extract_quotes(
        history_payload, "XS2800678224", "XFRA", date(2026, 12, 10), date(2026, 12, 11)
    ) == [
        {"date": "2026-12-10", "close": 1.30},
        {"date": "2026-12-11", "close": 1.25},
    ]


def test_rejects_unexpected_isin(history_payload):
    history_payload["data"][0]["isin"] = "XS0000000000"
    with pytest.raises(ValueError, match="unexpected ISIN"):
        extract_quotes(
            history_payload, "XS2800678224", "XFRA", date(2026, 12, 1), date(2026, 12, 12)
        )


def test_rejects_unexpected_venue(history_payload):
    history_payload["data"][0]["mic"] = "XHAM"
    with pytest.raises(ValueError, match="unexpected venue"):
        extract_quotes(
            history_payload, "XS2800678224", "XFRA", date(2026, 12, 1), date(2026, 12, 12)
        )


def test_ignores_missing_or_non_positive_close():
    payload = {
        "data": [
            {"date": "2026-12-10", "close": None},
            {"date": "2026-12-11", "close": 0},
        ]
    }
    assert extract_quotes(
        payload, "XS2800678224", "XFRA", date(2026, 12, 1), date(2026, 12, 12)
    ) == []


def test_rejects_duplicate_dates():
    payload = {
        "data": [
            {"date": "2026-12-11", "close": 1.20},
            {"date": "2026-12-11", "close": 1.25},
        ]
    }
    with pytest.raises(ValueError, match="Duplicate"):
        extract_quotes(
            payload, "XS2800678224", "XFRA", date(2026, 12, 1), date(2026, 12, 12)
        )


def test_build_request_creates_expected_time_dependent_headers():
    now = datetime(2026, 12, 12, 15, 4, 5, 123456, tzinfo=timezone.utc)
    params = {"isin": "XS2800678224", "mic": "XFRA"}
    url, headers = build_request(params, now)

    timestr = "2026-12-12T15:04:05.12345Z"
    assert url == f"{BASE_URL}?{urlencode(params)}"
    assert headers["client-date"] == timestr
    assert headers["x-client-traceid"] == hashlib.md5(
        f"{timestr}{url}{API_SALT}".encode("utf-8")
    ).hexdigest()
    assert headers["x-security"] == hashlib.md5(b"202612121504").hexdigest()
