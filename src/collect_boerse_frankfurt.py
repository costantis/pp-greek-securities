from __future__ import annotations

import hashlib
import logging
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import requests

from .common import merge_quotes, securities_for_source

BASE_URL = "https://api.boerse-frankfurt.de/v1/data/price_history"
# The public Börse Frankfurt website uses these request headers for its
# undocumented JSON API. The values are generated per request.
API_SALT = "w4ivc1ATTGta6njAZzMbkL3kJwxMfEAKDa3MNr"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def build_request(params: dict, now: datetime | None = None) -> tuple[str, dict[str, str]]:
    """Build the Frankfurt API URL and its time-dependent request headers."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now = now.astimezone(timezone.utc)

    # The website's current client-date format carries fractional seconds.
    timestr = now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond:06d}"[:5] + "Z"
    url = f"{BASE_URL}?{urlencode(params)}"
    traceid = hashlib.md5(f"{timestr}{url}{API_SALT}".encode("utf-8")).hexdigest()
    xsecurity = hashlib.md5(now.strftime("%Y%m%d%H%M").encode("ascii")).hexdigest()

    headers = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
        "Content-Type": "application/json; charset=UTF-8",
        "Origin": "https://www.boerse-frankfurt.de",
        "Referer": "https://www.boerse-frankfurt.de/",
        "User-Agent": USER_AGENT,
        "client-date": timestr,
        "x-client-traceid": traceid,
        "x-security": xsecurity,
    }
    return url, headers


def extract_quotes(payload: dict, isin: str, mic: str,
                   start_date: date, end_date: date) -> list[dict]:
    """Extract exact daily closing prices returned for an ISIN and venue."""
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise ValueError("Börse Frankfurt price_history response has no data list")

    quotes = []
    seen = set()
    for row in rows:
        row_isin = row.get("isin")
        if row_isin and str(row_isin).upper() != isin:
            raise ValueError(f"Börse Frankfurt returned unexpected ISIN {row_isin}")
        row_mic = row.get("mic")
        if row_mic and str(row_mic).upper() != mic:
            raise ValueError(f"Börse Frankfurt returned unexpected venue {row_mic}")

        raw_date = row.get("date")
        if not raw_date:
            continue
        quote_date = date.fromisoformat(str(raw_date)[:10])
        if quote_date < start_date or quote_date > end_date:
            continue

        # Use the API's daily close only. Do not substitute last, bid, ask or midpoint.
        raw_close = row.get("close")
        if raw_close is None:
            continue
        close = float(raw_close)
        if close <= 0:
            continue
        if quote_date in seen:
            raise ValueError(f"Duplicate Börse Frankfurt close for {isin} on {quote_date}")
        seen.add(quote_date)
        quotes.append({"date": quote_date.isoformat(), "close": close})

    return sorted(quotes, key=lambda row: row["date"])


def fetch_history(session: requests.Session, isin: str, mic: str,
                  start_date: date, end_date: date, timeout: int = 45) -> dict:
    params = {
        "limit": 50,
        "offset": 0,
        "isin": isin,
        "mic": mic,
        "minDate": start_date.isoformat(),
        "maxDate": end_date.isoformat(),
        "cleanSplit": "false",
        "cleanPayout": "false",
        "cleanSubscriptionRights": "false",
    }
    url, headers = build_request(params)
    response = session.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("Börse Frankfurt returned an unexpected JSON response")
    return payload


def collect(days: int = 7, timeout: int = 45,
            request_delay: float = 0.2) -> dict[str, int]:
    """Collect configured Frankfurt daily clean closing prices, append-only."""
    if days < 1:
        raise ValueError("days must be at least 1")

    securities = securities_for_source("boerse_frankfurt_xfra")
    if not securities:
        logging.info("No securities configured for Börse Frankfurt XFRA")
        return {}

    # Use Frankfurt's local date; the scheduled workflow runs after the bond
    # trading session has ended (17:30 CET).
    today = datetime.now(ZoneInfo("Europe/Berlin")).date()
    start_date = today - timedelta(days=days - 1)

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    added_by_isin = {}
    try:
        for index, security in enumerate(securities):
            isin = security["isin"]
            mic = str((security.get("source_config") or {}).get("mic", "XFRA")).upper()
            if index and request_delay:
                time.sleep(request_delay)
            payload = fetch_history(session, isin, mic, start_date, today, timeout)
            quotes = extract_quotes(payload, isin, mic, start_date, today)
            if not quotes:
                logging.warning(
                    "Börse Frankfurt returned no %s daily closing prices for %s "
                    "between %s and %s", mic, isin, start_date, today
                )
                continue

            for quote in quotes:
                logging.info(
                    "Börse Frankfurt %s %s (%s): clean close %.5f dated %s",
                    mic, isin, security["name"], quote["close"], quote["date"],
                )

            added = merge_quotes(isin, quotes, overwrite_existing=False)
            added_by_isin[isin] = added
            logging.info("Börse Frankfurt %s %s: appended %d new quote date(s)", mic, isin, added)

        if not added_by_isin:
            raise RuntimeError("Börse Frankfurt returned no prices for any configured security")
        return added_by_isin
    finally:
        session.close()



if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect()
