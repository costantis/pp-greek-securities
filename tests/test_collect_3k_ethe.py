from datetime import date

import pytest

from src.collect_3k_ethe import extract_quotes, is_plausible_nav


ETE_HTML = """
<table>
<tr><th>ISIN</th><th>Mutual Fund</th><th>Asset in €</th><th>Shares</th><th>Net Price in €</th><th>Return</th></tr>
<tr><td>GRF000135001</td><td>3K A/K Greek Value Domestic Equity Fund</td>
<td>40.755.865,12</td><td>1.293.772,46</td><td>31,5016</td><td>24,52%</td></tr>
<tr><td>GRF000365004</td><td>3K Global Equity Fund</td>
<td>26.465.093,57</td><td>2.399.324,11</td><td>11,0302</td><td>26,44%</td></tr>
<tr><td>GRF000455003</td><td>3K/Bank of Attica Premier Income Bond Fund</td>
<td>12.331.511,86</td><td>1.145.053,66</td><td>10,7694</td><td>0,36%</td></tr>
<tr><td>GRF000569001</td><td>3K Premier Income Bond 2028</td>
<td>27.544.715,31</td><td>2.753.213,76</td><td>10,0046</td><td>0,05%</td></tr>
</table>
"""


def test_extracts_all_three_3k_funds_by_exact_isin():
    assert extract_quotes(ETE_HTML, date(2026, 8, 6)) == {
        "GRF000135001": {"date": "2026-08-06", "close": 31.5016},
        "GRF000365004": {"date": "2026-08-06", "close": 11.0302},
        "GRF000455003": {"date": "2026-08-06", "close": 10.7694},
    }


def test_finds_nav_by_header_when_column_order_changes():
    reordered = """
    <table>
      <tr><th>ISIN</th><th>Fund</th><th>Net Price in €</th><th>Asset in €</th><th>Shares</th><th>Return</th></tr>
      <tr><td>GRF000135001</td><td>Greek Value</td><td>31,9665</td><td>41.000</td><td>1.297.713</td><td>2%</td></tr>
    </table>
    """
    assert extract_quotes(reordered, date(2026, 8, 20), ("GRF000135001",)) == {
        "GRF000135001": {"date": "2026-08-20", "close": 31.9665}
    }


def test_does_not_confuse_premier_income_2028_with_bank_of_attica_fund():
    html = ETE_HTML.replace(
        '<tr><td>GRF000455003</td><td>3K/Bank of Attica Premier Income Bond Fund</td>\n'
        '<td>12.331.511,86</td><td>1.145.053,66</td><td>10,7694</td><td>0,36%</td></tr>',
        "",
    )
    quotes = extract_quotes(html, date(2026, 8, 6))
    assert "GRF000455003" not in quotes
    assert "GRF000569001" not in quotes


def test_ignores_identical_duplicate_isin_rows():
    duplicate = ETE_HTML.replace("</table>", ETE_HTML.split("<table>")[1].split("</table>")[0] + "</table>")
    assert extract_quotes(duplicate, date(2026, 8, 6))["GRF000455003"]["close"] == 10.7694


def test_rejects_conflicting_duplicate_isin_rows():
    conflicting = ETE_HTML.replace(
        '<td>10,7694</td><td>0,36%</td></tr>',
        '<td>10,7694</td><td>0,36%</td></tr>\n'
        '<tr><td>GRF000455003</td><td>Duplicate</td><td>1</td><td>2</td><td>9,99</td><td>0%</td></tr>',
    )
    with pytest.raises(ValueError, match="Conflicting NAV values"):
        extract_quotes(conflicting, date(2026, 8, 6))


def test_returns_only_requested_isins():
    assert extract_quotes(
        ETE_HTML, date(2026, 8, 6), ("GRF000365004",)
    ) == {"GRF000365004": {"date": "2026-08-06", "close": 11.0302}}


def test_quarantines_extreme_nav_move():
    quote = {"date": "2026-08-20", "close": 1.145}
    history = {"2026-08-19": 10.7616}
    assert not is_plausible_nav(quote, history)


def test_accepts_normal_nav_move():
    quote = {"date": "2026-08-20", "close": 10.7615}
    history = {"2026-08-19": 10.7616}
    assert is_plausible_nav(quote, history)


def test_first_observation_is_not_blocked_without_history():
    assert is_plausible_nav({"date": "2026-08-20", "close": 1.145}, {})
