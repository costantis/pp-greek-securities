from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import yaml

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_JSON = ROOT / "public" / "json"
CONFIG_PATH = ROOT / "config" / "securities.yml"


def load_securities_config() -> dict:
    """Load the single source of truth for configured securities."""
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    if not isinstance(config.get("securities"), list):
        raise ValueError(f"Invalid securities configuration in {CONFIG_PATH}")
    return config


def securities_for_source(source: str) -> list[dict]:
    """Return securities assigned to a primary or additional collector source."""
    securities = load_securities_config()["securities"]
    return [
        security for security in securities
        if security.get("source") == source
        or source in (security.get("additional_sources") or [])
    ]


def load_existing(isin: str) -> dict[str, float]:
    path = PUBLIC_JSON / f"{isin}.json"
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return {
            str(row["date"]): float(row["close"])
            for row in payload
            if row.get("date") and row.get("close") is not None
        }
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(f"Invalid existing feed {path}: {exc}") from exc


def merge_quotes(
    isin: str,
    quotes: Iterable[dict],
    *,
    replace: bool = False,
    overwrite_existing: bool = True,
) -> int:
    existing = {} if replace else load_existing(isin)
    before = len(existing)
    for row in quotes:
        d = str(row["date"])
        value = float(row["close"])
        if value <= 0:
            raise ValueError(f"{isin}: non-positive quote on {d}: {value}")
        if d in existing and not overwrite_existing:
            continue
        existing[d] = value
    ordered = [{"date": d, "close": round(existing[d], 8)} for d in sorted(existing)]
    PUBLIC_JSON.mkdir(parents=True, exist_ok=True)
    (PUBLIC_JSON / f"{isin}.json").write_text(
        json.dumps(ordered, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return len(existing) - before


def parse_decimal(value: str) -> float:
    s = str(value).strip().replace("\u00a0", "").replace(" ", "")
    if not s:
        raise ValueError("empty numeric value")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s)
