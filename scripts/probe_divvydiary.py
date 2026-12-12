from __future__ import annotations

import argparse
import json
import re
from urllib.parse import urljoin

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
        api_payloads = []

        def capture_response(response):
            if "divvydiary.com" not in response.url:
                return
            responses.append((response.status, response.url))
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
            page.wait_for_timeout(8000)
            print(f"browser_final_url={page.url}", flush=True)
            print(f"browser_title={page.title()}", flush=True)
            body = re.sub(r"\\s+", " ", page.locator("body").inner_text(timeout=15000))
            print("browser_body=" + body[:5000], flush=True)
            print("browser_responses:", flush=True)
            for status, url in responses:
                print(f"{status} {url}", flush=True)
            print("browser_api_payloads:", flush=True)
            for payload in api_payloads:
                print("API_STATUS=" + str(payload["status"]), flush=True)
                print("API_URL=" + payload["url"], flush=True)
                print("API_CONTENT_TYPE=" + payload["content_type"], flush=True)
                print("API_BODY=" + payload["body"], flush=True)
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
        print(f"\\n=== {label} ===", flush=True)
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
            print(response.text[:500].replace("\\n", " "), flush=True)
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        print("title=" + (soup.title.get_text(" ", strip=True) if soup.title else "(none)"), flush=True)
        print("exact_isin_present=" + str("XS2800678224" in response.text), flush=True)

        page_text = re.sub(r"\\s+", " ", soup.get_text(" ", strip=True))
        print("body_excerpt=" + page_text[:1600], flush=True)
        if label == "robots_txt":
            print("robots_body=" + response.text, flush=True)

        print("script_sources:", flush=True)
        for tag in soup.find_all("script", src=True):
            script_url = urljoin(response.url, tag["src"])
            print(script_url, flush=True)
            try:
                js_response = session.get(script_url, timeout=30)
                print(f"script_status={js_response.status_code} bytes={len(js_response.content)}", flush=True)
                if js_response.status_code == 200 and script_url.endswith("/js/script.js"):
                    print("script_excerpt=" + re.sub(r"\\s+", " ", js_response.text[:5000]), flush=True)
            except requests.RequestException as exc:
                print(f"script_error={type(exc).__name__}: {exc}", flush=True)

    session.close()


if __name__ == "__main__":
    main()
