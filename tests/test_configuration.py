from src.common import load_securities_config, securities_for_source


def test_security_inventory_has_unique_isins():
    securities = load_securities_config()["securities"]
    isins = [security["isin"] for security in securities]
    assert len(isins) == len(set(isins))


def test_3k_funds_can_be_collected_from_both_sources():
    pdf_isins = {security["isin"] for security in securities_for_source("3k_pdf")}
    ete_isins = {security["isin"] for security in securities_for_source("3k_ethe")}
    assert {"GRF000135001", "GRF000365004", "GRF000455003"} <= pdf_isins
    assert {"GRF000135001", "GRF000365004", "GRF000455003"} <= ete_isins


def test_ete_fund_mappings_are_complete():
    funds = securities_for_source("ethe_daily_report")
    assert len(funds) == 3
    for security in funds:
        source_config = security["source_config"]
        assert source_config["fund_name"]
        assert source_config["company_id"]
        assert source_config["category"]


def test_euronext_bonds_have_exchange_symbols():
    bonds = securities_for_source("euronext_athens_corporate_bonds")
    assert len(bonds) == 5
    assert all(security["source_config"]["symbol"] for security in bonds)


def test_borsa_italiana_bonds_are_loaded_from_inventory():
    bonds = securities_for_source("borsa_italiana_btp")
    assert {security["isin"] for security in bonds} == {
        "IT0005421703",
        "IT0005583486",
    }


def test_excluded_and_paused_sources_remain_distinct():
    assert securities_for_source("excluded")[0]["isin"] == "GR0026445610"
    assert all(
        security["daily_enabled"] is False
        for security in securities_for_source("3k_pdf")
        if security["isin"] == "GRF000455003"
    )


def test_frankfurt_venue_is_configured_not_hardcoded():
    securities = securities_for_source("boerse_frankfurt_xfra")
    assert len(securities) == 1
    assert securities[0]["source_config"]["mic"] == "XFRA"
