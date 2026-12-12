from __future__ import annotations

import argparse
import json
import re
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

URLS = {
    "english": "https://divvydiary.com/en/air-baltic-corporation-a-s-16-5-24-29-bond-XS2800678224",
    "german": "https://divvydiary.com/de/air-baltic-corporation-a-s-16-5-24-29-anleihe-XS2800678224",
    "www_english": "https://www.divvydiary.com/en/air-baltic-corporation-a-s-16-5-24-29-bond-XS2800678224",
    "search_page": "https://divvydiary.com/en/symbols?securityTypes=BOND",
}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,de;q=0.8",
    "Referer": "https://divvydiary.com/en/",
}


def browser_probe() -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(locale="en-US")
        responses = []
        page.on("response", lambda response: responses.append(
            (response.status, response.url)
            if "divvydiary.com" in response.url else None
        ))
        try:
            response = page.goto(URLS["english"], wait_until="domcontentloaded", timeout=60000)
            print(f"browser_initial_status={response.status if response else None}", flush=True)
            page.wait_for_load_state("networkidle", timeout=30000)
            page.wait_for_timeout(8000)
            print(f"browser_final_url={page.url}", flush=True)
            print(f"browser_title={page.title()}", flush=True)
            body = re.sub(r"\\s+", " ", page.locator("body").inner_text(timeout=15000))
            print("browser_body=" + body[:5000], flush=True)
            print("browser_responses:", flush=True)
            for item in responses:
                if item:
                    print(f"{item[0]} {item[1]}", flush=True)
            print("browser_isin_present=" + str("XS2800678224" in body), flush=True)
            print("browser_xfra_present=" + str("XFRA" in body), flush=True)
        finally:
            browser.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    if args.browser:
        browser_probe()
        return

    session = requests.Session()
    session.headers.update(HEADERS)

    for label, url in [*URLS.items(), ("robots_txt", "https://divvydiary.com/robots.txt")]:
        print(f"\n=== {label} ===", flush=True)
        try:
            response = session.get(url, timeout=30)
        except requests.RequestException as exc:
            print(f"request_error={type(exc).__name__}: {exc}", flush=True)
            continue

        print(
            f"status={response.status_code} final_url={response.url} "
            f"content_type={response.headers.get('Content-Type', '')} "
            f"bytes={len(response.content)}",
            flush=True,
        )
        if response.status_code != 200:
            print(response.text[:500].replace("\n", " "), flush=True)
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        print("title=" + (soup.title.get_text(" ", strip=True) if soup.title else "(none)"), flush=True)
        print("exact_isin_present=" + str("XS2800678224" in response.text), flush=True)

        page_text = re.sub(r"\\s+", " ", soup.get_text(" ", strip=True))
        print("body_excerpt=" + page_text[:1600], flush=True)
        if label == "robots_txt":
            print("robots_body=" + response.text, flush=True)
        for marker in ("XS2800678224", "XFRA", "Quote Currency", "Value", "Air Baltic", "16.5"):
            pos = page_text.lower().find(marker.lower())
            if pos >= 0:
                print(f"TEXT[{marker}]={page_text[max(0, pos-160):pos+600]}", flush=True)

        print("robots_directives_not_checked_here", flush=True)
        print("script_sources:", flush=True)
        for tag in soup.find_all("script", src=True):
            script_url = urljoin(response.url, tag["src"])
            print(script_url, flush=True)
            try:
                js_response = session.get(script_url, timeout=30)
                print(f"script_status={js_response.status_code} bytes={len(js_response.content)}", flush=True)
                if js_response.status_code == 200 and "divvydiary.com/js/script.js" in script_url:
                    js_text = js_response.text
                    print("script_excerpt=" + re.sub(r"\\s+", " ", js_text[:5000]), flush=True)
                    js_candidates = set(re.findall(r"""(?:https?[^"'\\s<>]+|/[^"'\\s<>]+)""", js_text))
                    for candidate in sorted(js_candidates):
                        if any(k in candidate.lower() for k in ("api", "graphql", "price", "quote", "security", "symbol")):
                            print("script_candidate=" + urljoin(script_url, candidate)[:700], flush=True)
            except requests.RequestException as exc:
                print(f"script_error={type(exc).__name__}: {exc}", flush=True)
        for tag in soup.find_all("link", href=True):
            if tag.get("rel") and ("modulepreload" in tag.get("rel") or "stylesheet" in tag.get("rel")):
                print("asset_link=" + urljoin(response.url, tag["href"]), flush=True)

        # Report inline JSON/data references and likely price/history endpoints.
        candidates = set()
        patterns = [
            r"""https?[^"'\\s<>]+""",
            r"""(?:/|\\./)[^"'\\s<>]*(?:api|graphql|price|quote|history|bond|security)[^"'\\s<>]*""",
        ]
        for pattern in patterns:
            candidates.update(re.findall(pattern, response.text, flags=re.I))
        print("candidate_urls:", flush=True)
        for item in sorted(candidates):
            if any(k in item.lower() for k in ("api", "graphql", "price", "quote", "history", "bond", "security")):
                print(urljoin(response.url, item)[:700], flush=True)

        # Extract script blocks containing the exact ISIN or likely price keys.
        for idx, tag in enumerate(soup.find_all("script")):
            raw = tag.string or tag.get_text()
            if "XS2800678224" in raw or re.search(r'"(?:price|quote|isin|exchange|mic)"', raw, re.I):
                compact = re.sub(r"\\s+", " ", raw)
                print(f"INLINE_SCRIPT[{idx}]={compact[:1800]}", flush=True)

    session.close()


if __name__ == "__main__":
    main()
