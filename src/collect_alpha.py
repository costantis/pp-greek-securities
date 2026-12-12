from __future__ import annotations

import logging
import re
from datetime import datetime

import requests
from bs4 import BeautifulSoup

from .common import ROOT, merge_quotes, parse_decimal

URL = "https://www.alphamutual.gr/el/ta-amoivaia-kefalaia-mas/alpha-global-allocation-mikto-classic"
ISIN = "GRF000212008"
DATE_PRICE_RE = re.compile(
    r"Καθαρή\s+τιμή\s+μεριδίου\s*\(\s*(\d{2}\.\d{2}\.\d{4})\s*\)"
    r"\s*([0-9][0-9.]*,[0-9]+)\s*€?",
    re.IGNORECASE,
)


def extract_quote(html: str) -> dict:
    """Extract the fund's published NAV date and value from its official product page."""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    if ISIN not in text:
        raise ValueError(f"Expected ISIN {ISIN} was not found on the Alpha fund page")

    match = DATE_PRICE_RE.search(text)
    if not match:
        raise ValueError("Could not find 'Καθαρή τιμή μεριδίου (date)' followed by a NAV")

    quote_date = datetime.strptime(match.group(1), "%d.%m.%Y").date()
    nav = parse_decimal(match.group(2))
    if nav <= 0:
        raise ValueError(f"Invalid non-positive NAV: {nav}")

    return {"date": quote_date.isoformat(), "close": nav}


def collect(timeout: int = 45) -> dict:
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "el-GR,el;q=0.9,en;q=0.8",
    })
    response = session.get(URL, timeout=timeout)

    # Capture only non-sensitive response metadata and a short body excerpt.
    # This helps identify a CDN/WAF denial without logging cookies or full pages.
    if response.status_code >= 400:
        diagnostic_headers = {
            key: response.headers.get(key)
            for key in ("Server", "Via", "CF-Ray", "X-Cache", "Content-Type", "Retry-After")
            if response.headers.get(key) is not None
        }
        body_excerpt = re.sub(r"\s+", " ", response.text[:800]).strip()
        logging.error(
            "Alpha HTTP failure: status=%s final_url=%s headers=%s body_excerpt=%r",
            response.status_code, response.url, diagnostic_headers, body_excerpt,
        )
    response.raise_for_status()
    quote = extract_quote(response.text)

    # Merge only the current published NAV. Never replace the existing history.
    added = merge_quotes(ISIN, [quote])
    logging.info(
        "Alpha %s: NAV %.4f dated %s (%s)",
        ISIN, quote["close"], quote["date"],
        "new date added" if added else "date already present/updated",
    )
    return quote


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect()
