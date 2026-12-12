from src.collect_alpha import extract_quote


def test_extract_alpha_nav_from_product_page():
    html = """
    <html><body>
      <h1>ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Classic</h1>
      <div>ISIN</div><div>GRF000212008</div>
      <div>Καθαρή τιμή μεριδίου (07.08.2026)</div>
      <div>28,3930€</div>
    </body></html>
    """
    assert extract_quote(html) == {"date": "2026-08-07", "close": 28.393}


def test_reject_wrong_fund_isin():
    html = """
    <html><body>
      <div>GRF000999999</div>
      <div>Καθαρή τιμή μεριδίου (07.08.2026) 28,3930€</div>
    </body></html>
    """
    try:
        extract_quote(html)
    except ValueError as exc:
        assert "ISIN" in str(exc)
    else:
        raise AssertionError("Expected wrong ISIN to be rejected")


def test_reject_missing_price():
    html = """
    <html><body>
      <div>GRF000212008</div>
      <div>Καθαρή τιμή μεριδίου</div>
    </body></html>
    """
    try:
        extract_quote(html)
    except ValueError as exc:
        assert "NAV" in str(exc)
    else:
        raise AssertionError("Expected missing NAV to be rejected")
