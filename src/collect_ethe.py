from __future__ import annotations

import logging
import time
from datetime import date, timedelta

import requests
from bs4 import BeautifulSoup

from .common import merge_quotes, parse_decimal, securities_for_source

URL = "https://data.ethe.org.gr/index.php"

def configured_funds() -> dict[str, dict[str, str]]:
    """Read ETE report identifiers from the central security inventory."""
    funds = {}
    for security in securities_for_source("ethe_daily_report"):
        source_config = security.get("source_config") or {}
        required = ("fund_name", "company_id", "category")
        missing = [key for key in required if not source_config.get(key)]
        if missing:
            raise ValueError(
                f"{security['isin']}: missing ETE source_config fields: {', '.join(missing)}"
            )
        funds[security["isin"]] = {
            "name": source_config["fund_name"],
            "company_id": str(source_config["company_id"]),
            "category": str(source_config["category"]),
        }
    return funds



def extract_quotes(html: str, report_date: date, fund_names: dict[str, str]) -> dict[str, dict]:
    """Extract exact fund rows from an ETE daily report; never fuzzy-match names."""
    soup = BeautifulSoup(html, "html.parser")
    rows_by_name: dict[str, list[list[str]]] = {name.casefold(): [] for name in fund_names.values()}

    for row in soup.find_all("tr"):
        cells = [cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"])]
        if len(cells) < 5:
            continue
        key = cells[1].casefold()
        if key in rows_by_name:
            rows_by_name[key].append(cells)

    quotes = {}
    for isin, fund_name in fund_names.items():
        matches = rows_by_name[fund_name.casefold()]
        if len(matches) != 1:
            raise ValueError(
                f"Expected exactly one {fund_name!r} row for {report_date}, found {len(matches)}"
            )
        # ETE columns: row number, fund name, assets, units, NAV, performance.
        nav = parse_decimal(matches[0][4])
        if nav <= 0:
            raise ValueError(f"Invalid non-positive NAV for {isin} on {report_date}: {nav}")
        quotes[isin] = {"date": report_date.isoformat(), "close": nav}

    return quotes


def _fetch_report(session: requests.Session, report_date: date, company_id: str,
                  category: str, timeout: int) -> str:
    params = {
        "companyID": company_id,
        "lang": "el",
        "mfCategory": category,
        "newmenu": "Y",
        "option": "com_statistic",
        "reportDate": report_date.isoformat(),
        "view": "mfmcinformation",
    }
    response = session.get(URL, params=params, timeout=timeout)
    response.raise_for_status()
    return response.text


def collect(days: int = 7, timeout: int = 45, request_delay: float = 0.15) -> dict[str, int]:
    """Fetch recent weekday ETE reports and append quotes without changing existing history."""
    if days < 1:
        raise ValueError("days must be at least 1")

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "el-GR,el;q=0.9,en;q=0.8",
    })

    funds = configured_funds()
    if not funds:
        logging.info("No securities configured for the ETE daily report source")
        return {}

    fund_groups: dict[tuple[str, str], dict[str, str]] = {}
    for isin, fund in funds.items():
        fund_groups.setdefault((fund["company_id"], fund["category"]), {})[isin] = fund["name"]

    quotes_by_isin: dict[str, list[dict]] = {isin: [] for isin in funds}
    today = date.today()
    current = today - timedelta(days=days - 1)

    while current <= today:
        if current.weekday() < 5:
            for (company_id, category), fund_names in fund_groups.items():
                try:
                    html = _fetch_report(session, current, company_id, category, timeout)
                    quotes = extract_quotes(html, current, fund_names)
                except (requests.RequestException, ValueError) as exc:
                    logging.warning(
                        "ETE report skipped for companyID=%s date=%s: %s",
                        company_id, current, exc,
                    )
                else:
                    for isin, quote in quotes.items():
                        quotes_by_isin[isin].append(quote)
                        logging.info(
                            "ETE %s: NAV %.4f dated %s",
                            isin, quote["close"], quote["date"],
                        )
                if request_delay:
                    time.sleep(request_delay)
        current += timedelta(days=1)

    added_by_isin = {}
    for isin, quotes in quotes_by_isin.items():
        if not quotes:
            logging.warning("ETE returned no matching prices for %s in the last %d days", isin, days)
            continue
        added = merge_quotes(isin, quotes, overwrite_existing=False)
        added_by_isin[isin] = added
        logging.info("ETE %s: appended %d new quote date(s)", isin, added)

    if not added_by_isin:
        raise RuntimeError("ETE returned no matching prices for any configured fund")
    return added_by_isin


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect()
