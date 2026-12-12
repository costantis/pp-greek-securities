from __future__ import annotations

import argparse
import logging
import re
import time
import unicodedata
from datetime import date, datetime, timedelta
from urllib.parse import urljoin

import pymupdf
import requests
import yaml
from bs4 import BeautifulSoup

from .common import ROOT, merge_quotes

INDEX_URL = "https://www.3kip.gr/el/daily-prices"
DATE_RE = re.compile(r"(?<!\d)(\d{1,2}/\d{1,2}/\d{2,4})(?!\d)")
NUM_RE = re.compile(r"(?<![A-Za-z])[-+]?\d[\d.]*,\d{2,8}|(?<![A-Za-z])[-+]?\d+\.\d{2,8}")


def norm(s: str) -> str:
    """Normalize names for matching: ignore accents, case, punctuation and spacing."""
    s = unicodedata.normalize("NFKD", s.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^\w]+", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


def parse_date(s: str) -> date:
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unrecognised date: {s}")


def pdf_text(content: bytes) -> str:
    with pymupdf.open(stream=content, filetype="pdf") as doc:
        return "\n".join(page.get_text("text", sort=True) for page in doc)


def extract_fund_rows(text: str, securities: list[dict]) -> dict[str, list[dict]]:
    output = {s["isin"]: [] for s in securities}
    lines = [re.sub(r"\s+", " ", x).strip() for x in text.splitlines() if x.strip()]
    # Expected bulletin row layout: fund, date, total assets, units, NAV, subscription, redemption.
    # This positional assumption MUST be checked against current 3K PDFs before production use.
    for line in lines:
        nline = norm(line)
        for sec in securities:
            if norm(sec["pdf_match"]) not in nline:
                continue
            dm = DATE_RE.search(line)
            if not dm:
                continue
            try:
                qdate = parse_date(dm.group(1))
            except ValueError:
                continue
            nums = NUM_RE.findall(line[dm.end():])
            if len(nums) < 3:
                continue
            try:
                nav = float(nums[2].replace(".", "").replace(",", "."))
            except ValueError:
                continue
            if nav > 0:
                output[sec["isin"]].append({"date": qdate.isoformat(), "close": nav})
    return output


def discover_bulletins(session: requests.Session, start: date, end: date, timeout: int):
    response = session.get(INDEX_URL, timeout=timeout)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    found = {}
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "/download/announcement/" not in href:
            continue
        container = a
        for _ in range(4):
            if container is None:
                break
            dm = DATE_RE.search(container.get_text(" ", strip=True))
            if dm:
                try:
                    d = parse_date(dm.group(1))
                    found[d] = urljoin(INDEX_URL, href)
                    break
                except ValueError:
                    pass
            container = container.parent
    return sorted([(d, u) for d, u in found.items() if start <= d <= end])


def load_config():
    return yaml.safe_load((ROOT / "config" / "securities.yml").read_text(encoding="utf-8"))


def collect(years: int = 3, verbose: bool = False, days: int | None = None):
    cfg = load_config()
    securities = [s for s in cfg["securities"] if s.get("source") == "3k_pdf"]
    end = date.today()
    if days is not None:
        if days < 1:
            raise ValueError("--days must be at least 1")
        start = end - timedelta(days=days)
        securities = [s for s in securities if s.get("daily_enabled", True)]
        logging.info("Running incremental 3K update for the last %d calendar days", days)
    else:
        start = date(end.year - years, end.month, min(end.day, 28))
        logging.info("Running 3K history scan for %d years (append-only)", years)

    timeout = int(cfg["settings"].get("request_timeout_seconds", 45))
    delay = float(cfg["settings"].get("request_delay_seconds", 0.15))
    session = requests.Session()
    session.headers.update({"User-Agent": "pp-greek-securities/1.0"})
    bulletins = discover_bulletins(session, start, end, timeout)
    logging.info("Found %d 3K bulletin PDFs between %s and %s", len(bulletins), start, end)
    gathered = {s["isin"]: [] for s in securities}
    for idx, (listing_date, url) in enumerate(bulletins, 1):
        try:
            r = session.get(url, timeout=timeout)
            r.raise_for_status()
            rows = extract_fund_rows(pdf_text(r.content), securities)
            for isin, quotes in rows.items():
                gathered[isin].extend(quotes)
            if verbose:
                logging.info("[%d/%d] %s %s", idx, len(bulletins), listing_date,
                             {k: len(v) for k, v in rows.items()})
        except Exception as exc:
            logging.warning("Bulletin %s failed (%s): %s", listing_date, url, exc)
        time.sleep(delay)

    for sec in securities:
        rows = gathered[sec["isin"]]
        by_date = {r["date"]: r for r in rows}
        if not by_date:
            logging.warning("No new bulletin prices parsed for %s (%s); existing feed left untouched.",
                            sec["isin"], sec["name"])
            continue
        added = merge_quotes(
            sec["isin"], by_date.values(), replace=False, overwrite_existing=False
        )
        logging.info(
            "%s: parsed %d observations; appended %d new dates; coverage %s to %s",
            sec["isin"], len(by_date), added, min(by_date), max(by_date)
        )
    return gathered


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", type=int, default=3)
    parser.add_argument("--days", type=int, default=None,
                        help="Incremental lookback in calendar days; appends only missing dates")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    collect(args.years, args.verbose, args.days)
