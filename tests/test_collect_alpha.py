from src.collect_alpha import extract_quote


def _page(isin: str, panel_rows: str) -> str:
    return f"""
    <html><body>
      <h1>ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Classic</h1>
      <div>ISIN</div><div>{isin}</div>
      <div class="s-product-stats__panel__cont">
        <div class="s-product-stats__panel__body">
          <div class="s-product-stats__info">
            {panel_rows}
          </div>
        </div>
      </div>
    </body></html>
    """


def test_extract_alpha_nav_from_actual_product_panel():
    html = _page(
        "GRF000212008",
        """
        <div class="s-product-stats__info__row">
          <div class="s-product-stats__info__col">Καθαρή τιμή μεριδίου (10.12.2026)</div>
          <div class="s-product-stats__info__col">27,7656€</div>
        </div>
        <div class="s-product-stats__info__row">
          <div class="s-product-stats__info__col">Συνολικό ενεργητικό Α/Κ (10.12.2026)</div>
          <div class="s-product-stats__info__col">940.819.463,00€</div>
        </div>
        <div class="s-product-stats__info__row">
          <div class="s-product-stats__info__col">Απόδοση από αρχή έτους</div>
          <div class="s-product-stats__info__col">7,23%</div>
        </div>
        """,
    )
    assert extract_quote(html) == {"date": "2026-12-10", "close": 27.7656}


def test_reject_wrong_fund_isin():
    html = _page(
        "GRF000999999",
        """
        <div class="s-product-stats__info__row">
          <div class="s-product-stats__info__col">Καθαρή τιμή μεριδίου (07.08.2026)</div>
          <div class="s-product-stats__info__col">28,3930€</div>
        </div>
        """,
    )
    try:
        extract_quote(html)
    except ValueError as exc:
        assert "ISIN" in str(exc)
    else:
        raise AssertionError("Expected wrong ISIN to be rejected")


def test_reject_missing_price():
    html = _page(
        "GRF000212008",
        """
        <div class="s-product-stats__info__row">
          <div class="s-product-stats__info__col">Συνολικό ενεργητικό Α/Κ (10.12.2026)</div>
          <div class="s-product-stats__info__col">940.819.463,00€</div>
        </div>
        """,
    )
    try:
        extract_quote(html)
    except ValueError as exc:
        assert "NAV row" in str(exc)
    else:
        raise AssertionError("Expected missing NAV to be rejected")
