# Greek securities quotes for Portfolio Performance

A GitHub Actions project that collects historical and daily security prices and publishes static JSON quote feeds for [Portfolio Performance](https://www.portfolio-performance.info/).

## Current automated coverage

The **Daily quotes** workflow runs Monday to Friday at 20:30 UTC and can also be started manually from GitHub Actions. Each collector looks back over the most recent seven calendar days to recover from weekends, holidays or temporary source failures.

| Collector | Source | Current coverage | Quote type |
|---|---|---|---|
| `3k` | [3K daily bulletins](https://www.3kip.gr/el/daily-prices) | 3K Greek Value and International Equity (PDF matching enabled) | Fund NAV |
| `3k-ethe` | [ETE daily fund report](https://data.ethe.org.gr/) | Three 3K funds, matched by exact ISIN | Fund NAV |
| `ethe` | [ETE daily fund report](https://data.ethe.org.gr/) | Alpha Global Allocation and Eurobank Target Maturity III and VII | Fund NAV |
| `euronext-athens` | [Euronext Athens daily closing-price Excel](https://athens.euronext.com/en/market-data/statistics/eod-closing-prices/regulated/bonds) | Metlen, Elvalhalcor, Autohellas, GEK Terna and LAMDA bonds | Closing (clean) price |
| `borsa-italiana` | [Borsa Italiana chart history](https://www.borsaitaliana.it/) | Two Italian BTPs | Unadjusted closing price |

The 3K Premier Income fund is included in the ETE collector. Its 3K PDF matching is deliberately disabled until the fund/ISIN match is independently verified.

The Air Baltic Frankfurt collector is currently **not part of the scheduled workflow**: the Frankfurt API returned HTTP 403. Do not treat its configuration entry as an active daily feed. The Greek Treasury Bill is excluded from automatic collection.

## Adding a new security

First check whether the security can be collected by one of the existing source adapters. Prefer an official source, verify the exact ISIN, and establish what the reported value represents before enabling automatic publication.

### 1. Add the security metadata

Add an entry under `securities:` in `config/securities.yml`. Keep the ISIN exact and unique.

For example, a bond quoted by Euronext Athens:

```yaml
  - isin: GRC123456789
    name: Example company bond
    type: bond
    source: euronext_athens_corporate_bonds
    currency: EUR
    quote_kind: clean_price
    status: "Official Euronext Athens closing price; clean price"
```

Use the appropriate `type`, `source`, `currency` and `quote_kind`. The configuration is the single security inventory. All existing collectors now read their instrument lists and source-specific identifiers from this file; adding another security to an existing source does not require editing Python code.

### 2. Add the source-specific fields

Put all source-specific matching information under `source_config` in the same security entry. The existing collectors read these values directly from `config/securities.yml`; do not add the ISIN to a Python tuple or dictionary.

| Source | Required source-specific fields | Matching method |
|---|---|---|
| 3K PDF | `pdf_match` and `daily_enabled` (top-level fields) | Normalized fund name in the daily bulletin. Verify the row and NAV position before enabling daily collection. |
| 3K via ETE | None beyond the ISIN | Exact ISIN in the first report column. Use `additional_sources: [3k_ethe]` when the same fund is also collected by the 3K PDF adapter. |
| Alpha / Eurobank / other ETE fund | `source_config.fund_name`, `company_id`, `category` | Exact fund name (case-insensitive) in the ETE report. |
| Euronext Athens bond | `source_config.symbol` | Exact ISIN in the official daily Excel file; the symbol is retained for identification/logging. |
| Borsa Italiana BTP | No additional per-instrument field | Exact ISIN on the supported XMIL/MOT history endpoint. |
| Börse Frankfurt XFRA (currently paused) | `source_config.mic` | Exact ISIN and venue; not scheduled while the API returns HTTP 403. |

For example, an Euronext bond needs only one YAML entry:

```yaml
  - isin: GRC123456789
    name: Example company bond
    type: bond
    source: euronext_athens_corporate_bonds
    currency: EUR
    quote_kind: clean_price
    source_config:
      symbol: EXAMPLEB1
```

An ETE fund uses its exact report identity:

```yaml
  - isin: GRF000123456
    name: Example mutual fund
    type: mutual_fund
    source: ethe_daily_report
    currency: EUR
    quote_kind: nav
    source_config:
      fund_name: "EXACT NAME IN ETE REPORT"
      company_id: "34"
      category: ALL
```

The 3K funds currently use both `3k_pdf` and `3k_ethe`. Keep `source: 3k_pdf` for the PDF adapter and add `additional_sources: [3k_ethe]` to enable the ETE-by-ISIN adapter as well. This allows multiple independent sources to contribute to the same ISIN feed without duplicating its security definition.

For every new instrument, confirm the source reports the intended currency and quote convention. For bonds, establish whether the price is clean or dirty; never substitute a last price, bid/ask midpoint or another exchange's price for the selected source's closing price.

### 3. Add or update tests

Add tests under `tests/` for the relevant collector. Use a small, representative fixture based on the source's actual response format (HTML, Excel workbook, PDF text or JSON).

At minimum, test that:

- the exact ISIN or exact fund name is selected;
- similarly named instruments are not confused;
- the correct date and NAV/closing-price field are used;
- missing, zero, duplicate or unexpected instrument rows are rejected or ignored as appropriate.

Install the test runner and run the test suite locally:

```powershell
pip install pytest
python -m pytest
```

### 4. Test the collector before enabling scheduled publication

From the repository root, activate the virtual environment and run only the relevant collector over the recent seven-day window:

```powershell
python -m src.main --source euronext-athens --days 7
```

Replace `euronext-athens` with `3k`, `3k-ethe`, `ethe` or `borsa-italiana` as appropriate.

Inspect `public/json/<ISIN>.json` and compare at least a few dates and values against the source. Check the first and last dates, numeric precision, currency and clean/dirty-price convention. Do not enable a new mapping just because the request succeeded: the returned instrument and values must be verified.

For a 3K PDF historical scan, the collector also supports:

```powershell
python -m src.main --source 3k --years 3 --verbose
```

The other current daily adapters use a seven-day incremental window; historical backfills for them need to be sourced and checked separately.

### 5. Confirm append-only behaviour

The scheduled collectors call `merge_quotes(..., overwrite_existing=False)`. They:

- append dates that are not already in the feed;
- skip dates already present, even if the source returns a different value;
- preserve existing manually entered or previously collected history.

Do not change this policy casually. If an existing date needs correction, handle that as a deliberate, reviewed data correction rather than as part of routine collection.

### 6. Check workflow integration

If the security uses one of the five collectors already listed in `.github/workflows/daily-quotes.yml`, **no workflow change is needed**. Once its YAML mapping and tests are updated, the next scheduled run will include it.

If a genuinely new source is required, implement a new collector module and tests, then:
1. import and dispatch it in `src/main.py` (including a `--source` choice);
2. add a step for it in `.github/workflows/daily-quotes.yml`;
3. verify a manual GitHub Actions run and the GitHub Pages deployment.

After deployment, the feed is available at:

```text
https://costantis.github.io/pp-greek-securities/json/<ISIN>.json
```

## Local setup (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Run an individual source with `python -m src.main --source <source> --days 7`. Use an explicit source name for routine checks. The `all` option also invokes the experimental Frankfurt collector, which is currently not operational.

## Broker CSV historical import

A broker CSV can be used for a historical backfill:

Single-security CSV with `Date,Quote`:

```powershell
python -m src.import_broker_csv --file incoming/GRF000212008.csv --isin GRF000212008
```

Combined CSV with `ISIN,Date,Quote`:

```powershell
python -m src.import_broker_csv --file incoming/all-securities.csv
```

Pass `--date-column`, `--quote-column` or `--isin-column` for broker-specific headings. Review `reports/import-report.csv` and the resulting JSON carefully. Unlike the scheduled collectors, the CSV importer can replace a value for an existing date, so back up the feed and check duplicate dates before importing. Save Excel exports as CSV first. Never commit account statements, holdings, client identifiers or credentials.

## GitHub Pages

Enable **Settings → Pages → Build and deployment → Source: GitHub Actions**. The workflow publishes the contents of `public/` after each successful run.

## Portfolio Performance

For each security, choose JSON under Historical Quotes, enter its feed URL, and set:

- Date path: `$[*].date`
- Close path: `$[*].close`

The feed is an array of `{date, close}` objects, with dates in `YYYY-MM-DD` format. Set the security currency correctly in Portfolio Performance; no FX conversion is performed.

## Data quality and maintenance

- Use exact ISIN matching wherever the source provides an ISIN. If it does not, verify the exact instrument name and source-specific identifier.
- Do not mix bond clean and dirty prices or prices from different venues.
- Do not publish indicative, stale or unverified prices as daily closes.
- A source page, API or report layout can change. Inspect collector logs and feed coverage after changes and after manual runs.
- Keep source-specific parsing tests up to date whenever a collector or source format changes.
