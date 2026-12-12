from __future__ import annotations

import logging
import re
import time
from datetime import date, timedelta
from io import BytesIO

import requests
from openpyxl import load_workbook

from .common import merge_quotes, parse_decimal, securities_for_source

BASE_URL = (
    "https://athens.euronext.com/en/market-data/statistics/"
    "eod-closing-prices/regulated/bonds/0/{date}/xlsx"
)


def configured_bonds() -> dict[str, dict[str, str]]:
    """Read Euronext ISINs and exchange symbols from the central inventory."""
    bonds = {}
    for security in securities_for_source("euronext_athens_corporate_bonds"):
        source_config = security.get("source_config") or {}
        symbol = source_config.get("symbol")
        if not symbol:
            raise ValueError(f"{security['isin']}: missing Euronext source_config.symbol")
        bonds[security["isin"]] = {"name": security["name"], "symbol": str(symbol)}
    return bonds


def _normalise_header(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").casefold()).strip()


def _as_price(value: object) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    return parse_decimal(str(value))


def extract_quotes(content: bytes, report_date: date,
                   requested_isins: tuple[str, ...] | None = None) -> dict[str, dict]:
    """Read Euronext's official corporate-bond Excel closing-price file."""
    wanted = set(requested_isins if requested_isins is not None else configured_bonds())
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    matches: dict[str, list[float]] = {isin: [] for isin in wanted}

    try:
        for sheet in workbook.worksheets:
            rows = sheet.iter_rows(values_only=True)
            header_indexes = None
            for row in rows:
                cells = list(row)
                headers = [_normalise_header(value) for value in cells]
                isin_columns = [i for i, h in enumerate(headers) if h == "isin" or h.endswith(" isin") or h.startswith("isin ")]
                close_columns = [
                    i for i, h in enumerate(headers)
                    if "close" in h or "closing price" in h or h in {"price", "last price"}
                ]
                if isin_columns and close_columns:
                    header_indexes = (isin_columns[0], close_columns[0])
                    break
            if header_indexes is None:
                continue

            isin_col, close_col = header_indexes
            for row in rows:
                cells = list(row)
                if max(isin_col, close_col) >= len(cells):
                    continue
                isin_value = str(cells[isin_col] or "").strip().upper()
                if isin_value not in wanted:
                    continue
                raw_price = cells[close_col]
                if raw_price in (None, ""):
                    continue
                price = _as_price(raw_price)
                if price > 0:
                    matches[isin_value].append(price)
    finally:
        workbook.close()

    quotes = {}
    for isin, prices in matches.items():
        if len(prices) > 1:
            raise ValueError(f"Expected at most one {isin} row on {report_date}, found {len(prices)}")
        if prices:
            quotes[isin] = {"date": report_date.isoformat(), "close": prices[0]}
    return quotes


def _fetch_workbook(session: requests.Session, report_date: date, timeout: int) -> bytes | None:
    url = BASE_URL.format(date=report_date.strftime("%Y%m%d"))
    response = session.get(url, timeout=timeout)
    if response.status_code in (404, 410):
        return None
    response.raise_for_status()
    if not response.content:
        return None
    if not response.content.startswith(b"PK"):
        raise ValueError(f"Euronext response for {report_date} is not an XLSX workbook")
    return response.content


def collect(days: int = 7, timeout: int = 45,
            request_delay: float = 0.15) -> dict[str, int]:
    """Collect Euronext Athens corporate-bond clean closing prices, append-only."""
    if days < 1:
        raise ValueError("days must be at least 1")

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (compatible; PortfolioPerformanceQuotes/1.0)",
        "Accept": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,*/*",
    })

    bonds = configured_bonds()
    if not bonds:
        logging.info("No securities configured for Euronext Athens corporate bonds")
        return {}
    quotes_by_isin: dict[str, list[dict]] = {isin: [] for isin in bonds}
    today = date.today()
    current = today - timedelta(days=days - 1)

    while current <= today:
        if current.weekday() < 5:
            try:
                content = _fetch_workbook(session, current, timeout)
                if content:
                    quotes = extract_quotes(content, current)
                    for isin, quote in quotes.items():
                        quotes_by_isin[isin].append(quote)
                        logging.info("Euronext %s (%s): close %.4f dated %s",
                                     isin, bonds[isin]["symbol"], quote["close"], quote["date"])
                else:
                    logging.info("No Euronext corporate-bond file for %s", current)
            except (requests.RequestException, ValueError) as exc:
                logging.warning("Euronext corporate-bond file skipped for %s: %s", current, exc)
            if request_delay:
                time.sleep(request_delay)
        current += timedelta(days=1)

    added_by_isin = {}
    for isin, quotes in quotes_by_isin.items():
        if not quotes:
            logging.warning("Euronext returned no matching closing prices for %s in the last %d days",
                            isin, days)
            continue
        added = merge_quotes(isin, quotes, overwrite_existing=False)
        added_by_isin[isin] = added
        logging.info("Euronext %s: appended %d new quote date(s)", isin, added)

    if not added_by_isin:
        raise RuntimeError("Euronext returned no matching prices for any configured corporate bond")
    return added_by_isin


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect()
