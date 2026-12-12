from __future__ import annotations

import re
import sys
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

URLS = {
    "frankfurt": "https://www.finanzen.net/anleihen/a3lyhs-air-baltic-corporation-as-anleihe/fse",
    "historical": "https://www.finanzen.net/anleihen/historisch/a3lyhs-air-baltic-corporation-as-anleihe",
    "general": "https://www.finanzen.net/anleihen/a3lyhs-air-baltic-corporation-as-anleihe",
}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
    "Referer": "https://www.finanzen.net/",
}


def main() -> int:
    session = requests.Session()
    session.headers.update(HEADERS)
    failed = False

    for label, url in URLS.items():
        print(f"\n=== {label}: {url} ===", flush=True)
        try:
            response = session.get(url, timeout=30)
            print(f"HTTP {response.status_code}; final_host={urlparse(response.url).netloc}; "
                  f"content_type={response.headers.get('Content-Type', '')}; "
                  f"bytes={len(response.content)}", flush=True)
            if response.status_code != 200:
                failed = True
                continue

            soup = BeautifulSoup(response.text, "html.parser")
            title = soup.title.get_text(" ", strip=True) if soup.title else "(no title)"
            text = soup.get_text(" ", strip=True)
            print(f"title={title}", flush=True)
            print(f"exact_isin_present={'XS2800678224' in response.text}", flush=True)
            print(f"frankfurt_marker_present={bool(re.search(r'Frankfurt|FSE', text, re.I))}", flush=True)

            # Log a short excerpt around historical table headings and date/value pairs.
            for marker in ("Historische Kurse", "Times and Sales", "XS2800678224"):
                pos = text.find(marker)
                if pos >= 0:
                    excerpt = re.sub(r"\\s+", " ", text[max(0, pos - 100):pos + 900])
                    print(f"{marker}_excerpt={excerpt[:1000]}", flush=True)

            # Identify likely JSON/API URLs referenced by the page without exposing cookies.
            candidates = sorted({
                match.group(0)
                for match in re.finditer(
                    r"""https?[^"'\\s<>]+|(?:/[^"'\\s<>]*(?:chart|history|histor|kurs|quote)[^"'\\s<>]*)""",
                    response.text,
                    re.I,
                )
                if any(term in match.group(0).lower() for term in ("api", "chart", "history", "histor", "kurs", "quote"))
            })
            print("data_url_candidates:", flush=True)
            for candidate in candidates[:20]:
                print(candidate[:500], flush=True)

        except requests.RequestException as exc:
            failed = True
            print(f"REQUEST_ERROR: {type(exc).__name__}: {exc}", flush=True)

    session.close()
    return 0 if not failed else 0  # Diagnostic only; never block quote publication.


if __name__ == "__main__":
    sys.exit(main())
