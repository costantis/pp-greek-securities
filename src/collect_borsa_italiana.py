from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime, timedelta

import requests

from .common import merge_quotes, securities_for_source

CHART_TOKEN_URL = (
    "https://grafici.borsaitaliana.it/interactive-chart/"
    "IT0003128367-XMIL?lang=it"
)
HISTORY_URL = (
    "https://grafici.borsaitaliana.it/api/instruments/"
    "{isin},XMIL,ISIN/history/period"
)
TOKEN_RE = re.compile(r'token="([^"]+)"')




def _parse_date(value: str) -> date:
    return datetime.strptime(str(value), "%Y%m%d").date()


def extract_quotes(payload: dict, isin: str,
                   start_date: date, end_date: date) -> list[dict]:
    """Extract unadjusted daily closing prices for one exact ISIN."""
    transco = payload.get("transco") or {}
    if str(transco.get("code", "")).upper() != isin:
        raise ValueError(f"Borsa Italiana returned unexpected instrument for {isin}")

    history = payload.get("history") or {}
    points = history.get("historyDt") or []
    quotes = []
    seen = set()

    for point in points:
        quote_date = _parse_date(point["dt"])
        if quote_date < start_date or quote_date > end_date:
            continue
        raw_price = point.get("closePx")
        if raw_price is None:
            continue
        price = float(raw_price)
        if price <= 0:
            continue
        if quote_date in seen:
            raise ValueError(f"Duplicate Borsa Italiana quote for {isin} on {quote_date}")
        seen.add(quote_date)
        quotes.append({"date": quote_date.isoformat(), "close": price})

    return sorted(quotes, key=lambda row: row["date"])


def _warmup(session: requests.Session, timeout: int) -> str:
    response = session.get(CHART_TOKEN_URL, timeout=timeout)
    response.raise_for_status()
    match = TOKEN_RE.search(response.text)
    if not match:
        raise ValueError("Could not extract Borsa Italiana chart API token")
    return match.group(1)


def _fetch_history(session: requests.Session, token: str, isin: str,
                   timeout: int) -> dict:
    url = HISTORY_URL.format(isin=isin)
    response = session.get(
        url,
        params={"period": "1M", "adjustment": "false", "add-last-price": "false"},
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def collect(days: int = 7, timeout: int = 45,
            request_delay: float = 0.5) -> dict[str, int]:
    """Collect Borsa Italiana BTP closing prices, append-only."""
    if days < 1:
        raise ValueError("days must be at least 1")

    today = date.today()
    start_date = today - timedelta(days=days - 1)
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
    })

    try:
        token = _warmup(session, timeout)
        added_by_isin = {}
        bonds = securities_for_source("borsa_italiana_btp")
        if not bonds:
            logging.info("No securities configured for Borsa Italiana")
            return {}
        for index, security in enumerate(bonds):
            isin, name = security["isin"], security["name"]
            if index and request_delay:
                time.sleep(request_delay)
            payload = _fetch_history(session, token, isin, timeout)
            quotes = extract_quotes(payload, isin, start_date, today)
            if not quotes:
                logging.warning(
                    "Borsa Italiana returned no closing prices for %s (%s) in the last %d days",
                    isin, name, days,
                )
                continue
            for quote in quotes:
                logging.info(
                    "Borsa Italiana %s (%s): close %.5f dated %s",
                    isin, name, quote["close"], quote["date"],
                )
            added = merge_quotes(isin, quotes, overwrite_existing=False)
            added_by_isin[isin] = added
            logging.info("Borsa Italiana %s: appended %d new quote date(s)", isin, added)

        if not added_by_isin:
            raise RuntimeError("Borsa Italiana returned no prices for any configured BTP")
        return added_by_isin
    finally:
        session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect()
