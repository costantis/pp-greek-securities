from __future__ import annotations

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

SOURCES = {
    "alpha": "https://www.alphamutual.gr/en/our-products/mutual-fund-daily-prices",
    "eurobank": "https://www.eurobank.gr/el/retail/proionta-upiresies/proionta/ependuseis/amoibaia-kefalaia/gf-amoibaia-kefalaia/eurobank-asset-management-aedak/deltio-timon-aedak",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; pp-greek-securities/1.0)"}
INTERESTING = re.compile(r"(bulletin|deltio|price|nav|fund|date|history|api|search|download)", re.I)


def inspect(name: str, url: str, session: requests.Session) -> None:
    response = session.get(url, timeout=45)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    print(f"\\n=== {name.upper()} ===")
    print(f"URL: {response.url}")
    print(f"STATUS: {response.status_code}; CONTENT-TYPE: {response.headers.get('content-type')}; BYTES: {len(response.content)}")
    print(f"TITLE: {soup.title.get_text(' ', strip=True) if soup.title else '(none)'}")

    print("FORMS:")
    for form in soup.find_all("form"):
        fields = []
        for field in form.find_all(["input", "select", "button"]):
            fields.append({
                "tag": field.name,
                "type": field.get("type"),
                "name": field.get("name"),
                "id": field.get("id"),
                "value": field.get("value"),
                "action": field.get("action"),
            })
        print({"action": urljoin(response.url, form.get("action") or ""), "method": form.get("method"), "fields": fields})

    print("RELEVANT LINKS:")
    for anchor in soup.find_all("a", href=True):
        label = anchor.get_text(" ", strip=True)
        href = urljoin(response.url, anchor["href"])
        if INTERESTING.search(label + " " + href):
            print(f"{label[:100]} -> {href}")

    print("SCRIPTS:")
    script_urls = []
    for script in soup.find_all("script", src=True):
        script_url = urljoin(response.url, script["src"])
        script_urls.append(script_url)
        if INTERESTING.search(script_url):
            print(script_url)

    print("RELEVANT INLINE CONFIG:")
    for script in soup.find_all("script"):
        body = script.string or script.get_text()
        if body and INTERESTING.search(body):
            for line in body.splitlines():
                if INTERESTING.search(line):
                    print(line.strip()[:500])

    # Inspect same-origin JS bundles for likely date-search and download endpoints.
    print("JS ENDPOINT CLUES:")
    seen = 0
    for script_url in script_urls:
        if seen >= 15:
            break
        try:
            js = session.get(script_url, timeout=30)
            if not js.ok or len(js.content) > 5_000_000:
                continue
            body = js.text
        except requests.RequestException:
            continue
        patterns = re.compile(r"[^\\s\"']{0,100}(?:api/|/api|bulletin|deltio|download|search|history|date)[^\\s\"']{0,180}", re.I)
        matches = list(dict.fromkeys(patterns.findall(body)))
        if matches:
            print(f"FROM {script_url}")
            for match in matches[:35]:
                print(match[:300])
            seen += 1


def main() -> None:
    with requests.Session() as session:
        session.headers.update(HEADERS)
        for name, url in SOURCES.items():
            try:
                inspect(name, url, session)
            except Exception as exc:
                print(f"ERROR {name}: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
