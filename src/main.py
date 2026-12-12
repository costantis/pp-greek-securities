from __future__ import annotations
import argparse
import logging
from .collect_3k import collect as collect_3k
from .collect_ethe import collect as collect_ethe
from .collect_3k_ethe import collect as collect_3k_ethe
from .collect_euronext_athens import collect as collect_euronext_athens
from .collect_borsa_italiana import collect as collect_borsa_italiana
from .collect_boerse_frankfurt import collect as collect_boerse_frankfurt


def main():
    parser = argparse.ArgumentParser(description="Update Portfolio Performance JSON quote feeds")
    parser.add_argument("--source", choices=["3k", "3k-ethe", "ethe", "euronext-athens", "borsa-italiana", "boerse-frankfurt", "all"], default="all")
    parser.add_argument("--years", type=int, default=3)
    parser.add_argument("--days", type=int, default=None,
                        help="Incremental lookback in calendar days")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.source in ("3k", "all"):
        collect_3k(args.years, args.verbose, args.days)
    if args.source in ("3k-ethe", "all"):
        collect_3k_ethe(days=args.days or 7)
    if args.source in ("ethe", "all"):
        collect_ethe(days=args.days or 7)
    if args.source in ("euronext-athens", "all"):
        collect_euronext_athens(days=args.days or 7)
    if args.source in ("borsa-italiana", "all"):
        collect_borsa_italiana(days=args.days or 7)
    if args.source in ("boerse-frankfurt", "all"):
        collect_boerse_frankfurt(days=args.days or 7)


if __name__ == "__main__":
    main()
