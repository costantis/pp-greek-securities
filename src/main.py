from __future__ import annotations
import argparse
import logging
from .collect_3k import collect

def main():
    parser = argparse.ArgumentParser(description="Update Portfolio Performance JSON quote feeds")
    parser.add_argument("--source", choices=["3k", "all"], default="all")
    parser.add_argument("--years", type=int, default=3)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.source in ("3k", "all"):
        collect(args.years, args.verbose)
    logging.info("Automatic adapters for the other seven securities are not enabled yet.")

if __name__ == "__main__":
    main()
