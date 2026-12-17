import argparse
import os
import sys

from src.fetch import default_range, fetch_costs
from src.load import load
from src.transform import transform
from src.validate import validate


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Cost Explorer -> SQLite pipeline")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--db", default="output/costs.db")
    p.add_argument("--no-cache", action="store_true", help="Force a fresh API call (costs ~$0.01)")
    args = p.parse_args(argv)

    start, end = default_range(args.days)
    raw = fetch_costs(start, end, use_cache=not args.no_cache)
    rows = transform(raw)
    clean, problems = validate(rows)

    os.makedirs(os.path.dirname(args.db) or ".", exist_ok=True)
    n = load(clean, args.db)

    print(f"Range {start} to {end}: {len(rows)} rows fetched, {n} loaded, {len(problems)} rejected")
    for msg in problems[:10]:
        print(f"  rejected: {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
