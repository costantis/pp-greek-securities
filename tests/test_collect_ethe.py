from datetime import date

import pytest

from src.collect_ethe import extract_quote


HTML = """
<table>
<tr><td>32</td><td>ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Classic</td>
<td>720.724.729,24</td><td>25.957.459,48</td><td>27,7656</td><td>7,23%</td></tr>
<tr><td>33</td><td>ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Classic D</td>
<td>198.405.253,22</td><td>7.145.720,25</td><td>27,7656</td><td>7,23%</td></tr>
<tr><td>34</td><td>ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Institutional</td>
<td>21.216.982,28</td><td>752.077,37</td><td>28,2112</td><td>7,86%</td></tr>
<tr><td>35</td><td>ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ N</td>
<td>472.498,26</td><td>17.077,32</td><td>27,6682</td><td>6,94%</td></tr>
</table>
"""


def test_extracts_exact_classic_share_class():
    assert extract_quote(HTML, date(2026, 12, 10)) == {
        "date": "2026-12-10",
        "close": 27.7656,
    }


def test_does_not_match_classic_d_or_other_classes():
    html = HTML.replace("ΜΙΚΤΟ Classic</td>", "ΜΙΚΤΟ Unrelated</td>")
    with pytest.raises(ValueError, match="found 0"):
        extract_quote(html, date(2026, 12, 10))


def test_rejects_duplicate_exact_rows():
    html = HTML.replace("</table>", HTML.split("<table>")[1].split("</table>")[0] + "</table>")
    with pytest.raises(ValueError, match="found 2"):
        extract_quote(html, date(2026, 12, 10))
