from __future__ import annotations

import logging
import time
from datetime import date, datetime, timedelta

import requests
from bs4 import BeautifulSoup

from .common import merge_quotes, parse_decimal

URL = "https://data.ethe.org.gr/index.php"
ISIN = "GRF000212008"
FUND_NAME = "ALPHA GLOBAL ALLOCATION ΜΙΚΤΟ Classic"
PARAMS = {
    "companyID": "12",
    "lang": "el",
    "mfCategory": "NEWNOFOF",
    "newmenu": "Y",
    "option": "com_statistic",
    "view": "mfmcinformation",
}


def extract_quote(html: str, report_date: date) -> dict:
    """Extract only the exact Alpha Global Allocation Classic share class."""
    soup = BeautifulSoup(html, "html.parser")
    matches = []

    for row in soup.find_all("tr"):
        cells = [cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"])]
        if len(cells) >= 5 and cells[1].casefold() == FUND_NAME.casefold():
            matches.append(cells)

    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one {FUND_NAME!r} row for {report_date}, found {len(matches)}"
        )

    # ETE columns: row number, fund/share class, assets, units, NAV, performance.
    nav = parse_decimal(matches[0][4])
    if nav <= 0:
        raise ValueError(f"Invalid non-positive NAV for {report_date}: {nav}")

    return {"date": report_date.isoformat(), "close": nav}


def _fetch_quote(session: requests.Session, report_date: date, timeout: int) -> dict:
    params = {**PARAMS, "reportDate": report_date.isoformat()}
    response = session.get(URL, params=params, timeout=timeout)
    response.raise_for_status()
    return extract_quote(response.text, report_date)


def collect(days: int = 7, timeout: int = 45, request_delay: float = 0.15) -> int:
    """Fetch recent weekday reports and append new dates without changing existing history."""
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

    today = date.today()
    start = today - timedelta(days=days - 1)
    quotes = []
    current = start
    while current <= today:
        if current.weekday() < 5:
            try:
                quote = _fetch_quote(session, current, timeout)
            except ValueError as exc:
                # A missing row on a non-publication weekday is not silently assigned
                # to another date; log and continue so other dates can be collected.
                logging.warning("ETE report skipped for %s: %s", current, exc)
            else:
                quotes.append(quote)
                logging.info("ETE %s: NAV %.4f dated %s", ISIN, quote["close"], quote["date"])
            if request_delay:
                time.sleep(request_delay)
        current += timedelta(days=1)

    if not quotes:
        raise RuntimeError("ETE returned no matching Alpha Global Allocation Classic prices")

    added = merge_quotes(ISIN, quotes, overwrite_existing=False)
    logging.info("ETE %s: appended %d new quote date(s)", ISIN, added)
    return added


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect()
