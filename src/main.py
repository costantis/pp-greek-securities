from __future__ import annotations
import argparse
import logging
from .collect_3k import collect as collect_3k
from .collect_alpha import collect as collect_alpha


def main():
    parser = argparse.ArgumentParser(description="Update Portfolio Performance JSON quote feeds")
    parser.add_argument("--source", choices=["3k", "alpha", "all"], default="all")
    parser.add_argument("--years", type=int, default=3)
    parser.add_argument("--days", type=int, default=None,
                        help="Incremental 3K lookback in calendar days")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.source in ("3k", "all"):
        collect_3k(args.years, args.verbose, args.days)
    if args.source in ("alpha", "all"):
        collect_alpha()
    logging.info("Automatic adapters for Eurobank and the bond securities are not enabled yet.")


if __name__ == "__main__":
    main()
