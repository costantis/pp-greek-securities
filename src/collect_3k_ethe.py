from __future__ import annotations

import logging
import time
from datetime import date, timedelta

import requests
from bs4 import BeautifulSoup

from .common import merge_quotes, parse_decimal, securities_for_source

URL = "https://data.ethe.org.gr/index.php"


def configured_isins() -> tuple[str, ...]:
    return tuple(security["isin"] for security in securities_for_source("3k_ethe"))


def extract_quotes(html: str, report_date: date, isins: tuple[str, ...] | None = None) -> dict[str, dict]:
    """Extract NAVs by exact ISIN from ETE's market-data-by-date report."""
    isins = isins if isins is not None else configured_isins()
    soup = BeautifulSoup(html, "html.parser")
    rows_by_isin: dict[str, list[list[str]]] = {isin: [] for isin in isins}

    for row in soup.find_all("tr"):
        cells = [cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"])]
        if len(cells) < 5:
            continue
        isin = cells[0].strip().upper()
        if isin in rows_by_isin:
            rows_by_isin[isin].append(cells)

    quotes = {}
    for isin in isins:
        matches = rows_by_isin[isin]
        if len(matches) > 1:
            raise ValueError(
                f"Expected at most one row for {isin} on {report_date}, found {len(matches)}"
            )
        if not matches:
            continue
        # ETE columns: ISIN, fund name, assets, units, NAV, performance.
        nav = parse_decimal(matches[0][4])
        if nav <= 0:
            raise ValueError(f"Invalid non-positive NAV for {isin} on {report_date}: {nav}")
        quotes[isin] = {"date": report_date.isoformat(), "close": nav}

    return quotes


def _fetch_report(session: requests.Session, report_date: date, timeout: int) -> str:
    params = {
        "lang": "en",
        "newmenu": "Y",
        "reportDate": report_date.isoformat(),
        "view": "mfbreakdowndate",
    }
    response = session.get(URL, params=params, timeout=timeout)
    response.raise_for_status()
    return response.text


def collect(days: int = 7, timeout: int = 45, request_delay: float = 0.15) -> dict[str, int]:
    """Fetch recent ETE reports and append quotes by ISIN, without overwriting history."""
    if days < 1:
        raise ValueError("days must be at least 1")

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9,el;q=0.8",
    })

    isins = configured_isins()
    if not isins:
        logging.info("No securities configured for the 3K ETE source")
        return {}
    quotes_by_isin: dict[str, list[dict]] = {isin: [] for isin in isins}
    today = date.today()
    current = today - timedelta(days=days - 1)

    while current <= today:
        if current.weekday() < 5:
            try:
                html = _fetch_report(session, current, timeout)
                quotes = extract_quotes(html, current)
            except (requests.RequestException, ValueError) as exc:
                logging.warning("3K ETE report skipped for %s: %s", current, exc)
            else:
                for isin, quote in quotes.items():
                    quotes_by_isin[isin].append(quote)
                    logging.info(
                        "3K ETE %s: NAV %.4f dated %s",
                        isin, quote["close"], quote["date"],
                    )
                missing = set(isins) - set(quotes)
                if missing:
                    logging.warning("3K ETE report %s has no row for: %s", current, ", ".join(sorted(missing)))
            if request_delay:
                time.sleep(request_delay)
        current += timedelta(days=1)

    added_by_isin = {}
    for isin, quotes in quotes_by_isin.items():
        if not quotes:
            logging.warning("3K ETE returned no matching prices for %s in the last %d days", isin, days)
            continue
        added = merge_quotes(isin, quotes, overwrite_existing=False)
        added_by_isin[isin] = added
        logging.info("3K ETE %s: appended %d new quote date(s)", isin, added)

    if not any(quotes_by_isin.values()):
        raise RuntimeError("3K ETE returned no matching prices for any configured ISIN")
    return added_by_isin


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect()
