from __future__ import annotations

import argparse
import re
from datetime import date, timedelta
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

URLS = {
    "english": "https://divvydiary.com/en/air-baltic-corporation-a-s-16-5-24-29-bond-XS2800678224",
    "german": "https://divvydiary.com/de/air-baltic-corporation-a-s-16-5-24-29-anleihe-XS2800678224",
    "www_english": "https://www.divvydiary.com/en/air-baltic-corporation-a-s-16-5-24-29-bond-XS2800678224",
    "search_page": "https://divvydiary.com/en/symbols?securityTypes=BOND",
}


def browser_probe() -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(locale="en-US")
        responses = []
        api_payloads = []
        js_urls = set()

        def capture_response(response):
            if "divvydiary.com" not in response.url:
                return
            responses.append((response.status, response.url))
            if response.url.endswith(".js"):
                js_urls.add(response.url)
            if "api.divvydiary.com" in response.url:
                try:
                    body = response.text()
                except Exception as exc:
                    body = f"<body unavailable: {type(exc).__name__}: {exc}>"
                api_payloads.append({
                    "status": response.status,
                    "url": response.url,
                    "content_type": response.headers.get("content-type", ""),
                    "body": body[:16000],
                })

        page.on("response", capture_response)
        try:
            response = page.goto(URLS["english"], wait_until="domcontentloaded", timeout=60000)
            print(f"browser_initial_status={response.status if response else None}", flush=True)
            page.wait_for_load_state("networkidle", timeout=30000)
            page.wait_for_timeout(5000)
            print(f"browser_final_url={page.url}", flush=True)
            print(f"browser_title={page.title()}", flush=True)
            body = re.sub(r"\\s+", " ", page.locator("body").inner_text(timeout=15000))
            print("browser_body=" + body[:3000], flush=True)

            print("browser_responses:", flush=True)
            for status, url in responses:
                print(f"{status} {url}", flush=True)

            print("browser_api_payloads:", flush=True)
            for payload in api_payloads:
                print("API_STATUS=" + str(payload["status"]), flush=True)
                print("API_URL=" + payload["url"], flush=True)
                print("API_CONTENT_TYPE=" + payload["content_type"], flush=True)
                print("API_BODY=" + payload["body"], flush=True)

            print("frontend_endpoint_candidates:", flush=True)
            for js_url in sorted(js_urls):
                try:
                    js_response = page.request.get(js_url, timeout=30000)
                    if js_response.status != 200:
                        continue
                    js_text = js_response.text()
                    if "/symbols/:isin/quotes" in js_text:
                        pos = js_text.find("/symbols/:isin/quotes")
                        print("QUOTES_ENDPOINT_CONTEXT=" + js_text[max(0, pos-1800):pos+2200], flush=True)
                    patterns = [
                        r'["\']https?://api\\.divvydiary\\.com[^"\']+',
                        r'["\'][^"\']{0,100}(?:history|historical|price|quote|chart|timeseries)[^"\']{0,100}["\']',
                        r'["\'][^"\']{0,100}/symbols/[^"\']{0,160}["\']',
                    ]
                    found = set()
                    for pattern in patterns:
                        found.update(re.findall(pattern, js_text, flags=re.I))
                    if found:
                        print("JS_ASSET=" + js_url, flush=True)
                        for item in sorted(found):
                            if "quotes" in item.lower() or "history" in item.lower():
                                print("JS_CANDIDATE=" + item[:500], flush=True)
                except Exception as exc:
                    print(f"JS_SCAN_ERROR={js_url} {type(exc).__name__}: {exc}", flush=True)

            print("direct_quotes_endpoint_tests:", flush=True)
            base = "https://api.divvydiary.com/symbols/XS2800678224/quotes"
            for suffix in ("", "?timeframe=1Y", "?timeframe=MAX", "?from=2024-01-01", "?from=2026-12-01"):
                try:
                    api_response = page.request.get(base + suffix, timeout=30000)
                    payload_text = api_response.text()
                    print(
                        f"QUOTES_TEST url={base + suffix} status={api_response.status} "
                        f"type={api_response.headers.get('content-type')} body={payload_text[:12000]}",
                        flush=True,
                    )
                except Exception as exc:
                    print(f"QUOTES_TEST suffix={suffix} ERROR={type(exc).__name__}: {exc}", flush=True)

            print("returns_endpoint_date_sampling:", flush=True)
            for offset in range(7, 0, -1):
                from_date = date(2026, 12, 12) - timedelta(days=offset)
                api_url = (
                    "https://api.divvydiary.com/symbols/XS2800678224/returns"
                    f"?from={from_date.isoformat()}&drip=true&currency=EUR"
                )
                try:
                    api_response = page.request.get(api_url, timeout=30000)
                    payload = api_response.json() if api_response.ok else {}
                    print(
                        f"FROM={from_date} STATUS={api_response.status} "
                        f"START={payload.get('startQuote', {})} END={payload.get('endQuote', {})}",
                        flush=True,
                    )
                except Exception as exc:
                    print(f"FROM={from_date} ERROR={type(exc).__name__}: {exc}", flush=True)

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
    for label, url in [*URLS.items(), ("robots_txt", "https://divvydiary.com/robots.txt")]:
        print(f"\\n=== {label} ===", flush=True)
        try:
            response = session.get(url, timeout=30)
        except requests.RequestException as exc:
            print(f"request_error={type(exc).__name__}: {exc}", flush=True)
            continue
        print(
            f"status={response.status_code} final_url={response.url} "
            f"content_type={response.headers.get('Content-Type', '')} bytes={len(response.content)}",
            flush=True,
        )
        if response.status_code == 200 and label != "robots_txt":
            soup = BeautifulSoup(response.text, "html.parser")
            print("title=" + (soup.title.get_text(" ", strip=True) if soup.title else "(none)"), flush=True)
        elif label == "robots_txt":
            print("robots_body=" + response.text, flush=True)
    session.close()


if __name__ == "__main__":
    main()
