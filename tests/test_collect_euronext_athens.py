from datetime import date
from io import BytesIO

import pytest
from openpyxl import Workbook

from src.collect_euronext_athens import extract_quotes


def workbook_bytes(rows):
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    stream = BytesIO()
    workbook.save(stream)
    workbook.close()
    return stream.getvalue()


@pytest.fixture
def euronext_xlsx():
    return workbook_bytes([
        ["Euronext Athens - Corporate Bonds", None, None],
        ["ISIN", "Symbol", "Closing Price"],
        ["GRC3931237D6", "MYTILB2", 99.85],
        ["GRC281121BD8", "ELHAB1", 97.0],
        ["GRC3371241B9", "OTOELB1", 101.25],
        ["GRC1451259D4", "GEKTERNAB4", 99.125],
        ["GRC2451266D7", "LMDB4", 97.89],
        ["XS2800678224", "OTHER", 88.0],
    ])


def test_extracts_only_configured_bonds_by_exact_isin(euronext_xlsx):
    assert extract_quotes(euronext_xlsx, date(2026, 12, 11)) == {
        "GRC3931237D6": {"date": "2026-12-11", "close": 99.85},
        "GRC281121BD8": {"date": "2026-12-11", "close": 97.0},
        "GRC3371241B9": {"date": "2026-12-11", "close": 101.25},
        "GRC1451259D4": {"date": "2026-12-11", "close": 99.125},
        "GRC2451266D7": {"date": "2026-12-11", "close": 97.89},
    }


def test_uses_exchange_close_not_accrued_interest(euronext_xlsx):
    result = extract_quotes(euronext_xlsx, date(2026, 12, 11), ("GRC3931237D6",))
    assert result["GRC3931237D6"]["close"] == 99.85


def test_ignores_zero_or_missing_prices():
    data = workbook_bytes([
        ["ISIN", "Symbol", "Closing Price"],
        ["GRC3931237D6", "MYTILB2", 0],
        ["GRC281121BD8", "ELHAB1", None],
    ])
    assert extract_quotes(data, date(2026, 12, 11)) == {}


def test_rejects_duplicate_isin_rows():
    data = workbook_bytes([
        ["ISIN", "Symbol", "Closing Price"],
        ["GRC3931237D6", "MYTILB2", 99.85],
        ["GRC3931237D6", "MYTILB2", 99.90],
    ])
    with pytest.raises(ValueError, match="found 2"):
        extract_quotes(data, date(2026, 12, 11), ("GRC3931237D6",))


def test_supports_decimal_comma_strings():
    data = workbook_bytes([
        ["ISIN", "Symbol", "Closing Price"],
        ["GRC3931237D6", "MYTILB2", "99,8500"],
    ])
    assert extract_quotes(data, date(2026, 12, 11), ("GRC3931237D6",)) == {
        "GRC3931237D6": {"date": "2026-12-11", "close": 99.85}
    }
