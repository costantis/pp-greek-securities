from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path

from .common import ROOT, merge_quotes, parse_decimal

def parse_date(value: str) -> str:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"Unsupported date {value!r}")

def main():
    p = argparse.ArgumentParser(description="Import broker historical quotes from CSV")
    p.add_argument("--file", required=True)
    p.add_argument("--isin", help="Use when the CSV contains only one security")
    p.add_argument("--isin-column", default="ISIN")
    p.add_argument("--date-column", default="Date")
    p.add_argument("--quote-column", default="Quote")
    args = p.parse_args()
    path = Path(args.file)
    if not path.is_file():
        raise SystemExit(f"CSV file not found: {path}")
    imported = {}
    rejected = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        required = {args.date_column, args.quote_column}
        if not required.issubset(set(reader.fieldnames or [])):
            raise SystemExit(f"Missing columns {required}; found {reader.fieldnames}")
        for line_no, row in enumerate(reader, 2):
            isin = args.isin or (row.get(args.isin_column) or "").strip()
            if not isin:
                rejected.append((line_no, "missing ISIN"))
                continue
            try:
                imported.setdefault(isin, []).append({
                    "date": parse_date(row[args.date_column]),
                    "close": parse_decimal(row[args.quote_column]),
                })
            except Exception as exc:
                rejected.append((line_no, str(exc)))
    report_dir = ROOT / "reports"
    report_dir.mkdir(exist_ok=True)
    report_path = report_dir / "import-report.csv"
    for isin, quotes in imported.items():
        merge_quotes(isin, quotes)
    with report_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["line", "issue"])
        w.writerows(rejected)
    print(f"Imported ISINs: {len(imported)}")
    for isin, rows in imported.items():
        print(f"  {isin}: {len(rows)} rows, {min(x['date'] for x in rows)} to {max(x['date'] for x in rows)}")
    print(f"Rejected rows: {len(rejected)}; report: {report_path}")

if __name__ == "__main__":
    main()
