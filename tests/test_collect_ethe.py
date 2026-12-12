from datetime import date

import pytest

from src.collect_ethe import extract_quotes


ALPHA_HTML = """
<table>
<tr><td>32</td><td>ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Classic</td>
<td>720.724.729,24</td><td>25.957.459,48</td><td>27,7656</td><td>7,23%</td></tr>
<tr><td>33</td><td>ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Classic D</td>
<td>198.405.253,22</td><td>7.145.720,25</td><td>27,7656</td><td>7,23%</td></tr>
</table>
"""

EUROBANK_HTML = """
<table>
<tr><td>48</td><td>EUROBANK DIS GF TARGET MATURITY II ΟΜΟΛΟΓΙΑΚΟ</td>
<td>42.321.451,09</td><td>3.886.509,48</td><td>10,8893</td><td>0,61%</td></tr>
<tr><td>49</td><td>EUROBANK DIS GF TARGET MATURITY III ΟΜΟΛΟΓΙΑΚΟ</td>
<td>223.677.421,40</td><td>20.889.593,66</td><td>10,7076</td><td>-2,30%</td></tr>
<tr><td>50</td><td>EUROBANK DIS GF TARGET MATURITY VII ΟΜΟΛΟΓΙΑΚΟ</td>
<td>201.326.913,47</td><td>19.307.546,15</td><td>10,4274</td><td>-2,46%</td></tr>
</table>
"""


def test_extracts_alpha_classic():
    assert extract_quotes(
        ALPHA_HTML, date(2026, 12, 10),
        {"GRF000212008": "ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Classic"},
    ) == {"GRF000212008": {"date": "2026-12-10", "close": 27.7656}}


def test_extracts_both_eurobank_funds_by_exact_name():
    assert extract_quotes(
        EUROBANK_HTML, date(2026, 12, 9),
        {
            "GRF000411006": "EUROBANK DIS GF TARGET MATURITY III ΟΜΟΛΟΓΙΑΚΟ",
            "GRF000462009": "EUROBANK DIS GF TARGET MATURITY VII ΟΜΟΛΟΓΙΑΚΟ",
        },
    ) == {
        "GRF000411006": {"date": "2026-12-09", "close": 10.7076},
        "GRF000462009": {"date": "2026-12-09", "close": 10.4274},
    }


def test_does_not_confuse_target_maturity_ii_with_iii():
    with pytest.raises(ValueError, match="found 0"):
        extract_quotes(
            EUROBANK_HTML, date(2026, 12, 9),
            {"GRF000411006": "EUROBANK DIS GF TARGET MATURITY IV ΟΜΟΛΟΓΙΑΚΟ"},
        )


def test_rejects_duplicate_exact_rows():
    duplicate = EUROBANK_HTML.replace("</table>", EUROBANK_HTML.split("<table>")[1].split("</table>")[0] + "</table>")
    with pytest.raises(ValueError, match="found 2"):
        extract_quotes(
            duplicate, date(2026, 12, 9),
            {"GRF000411006": "EUROBANK DIS GF TARGET MATURITY III ΟΜΟΛΟΓΙΑΚΟ"},
        )
