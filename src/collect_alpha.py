from __future__ import annotations

import logging
import re
from datetime import datetime

import requests
from bs4 import BeautifulSoup

from .common import ROOT, merge_quotes, parse_decimal

URL = "https://www.alphamutual.gr/el/ta-amoivaia-kefalaia-mas/alpha-global-allocation-mikto-classic"
ISIN = "GRF000212008"
DATE_RE = re.compile(r"\((\d{2}\.\d{2}\.\d{4})\)")


def extract_quote(html: str) -> dict:
    """Extract the NAV from the dedicated statistics row on Alpha's product page."""
    soup = BeautifulSoup(html, "html.parser")
    page_text = soup.get_text(" ", strip=True)

    if ISIN not in page_text:
        raise ValueError(f"Expected ISIN {ISIN} was not found on the Alpha fund page")

    panel = soup.select_one("div.s-product-stats__panel__cont")
    if panel is None:
        raise ValueError("Alpha product statistics panel not found")

    for row in panel.select(".s-product-stats__info__row"):
        columns = row.select(".s-product-stats__info__col")
        if len(columns) < 2:
            continue

        label = columns[0].get_text(" ", strip=True)
        if not label.casefold().startswith("καθαρή τιμή μεριδίου".casefold()):
            continue

        date_match = DATE_RE.search(label)
        if not date_match:
            raise ValueError(f"Could not extract valuation date from Alpha NAV label: {label!r}")

        value_text = columns[1].get_text(" ", strip=True).replace("€", "")
        nav = parse_decimal(value_text)
        if nav <= 0:
            raise ValueError(f"Invalid non-positive NAV: {nav}")

        quote_date = datetime.strptime(date_match.group(1), "%d.%m.%Y").date()
        return {"date": quote_date.isoformat(), "close": nav}

    raise ValueError("Alpha NAV row ('Καθαρή τιμή μεριδίου') not found in statistics panel")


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
