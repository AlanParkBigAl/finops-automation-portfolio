import argparse
import sys

from src.report import expensive_services, write_chart, write_csv


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Write the expensive-services CSV and daily chart")
    p.add_argument("--db", default="output/costs.db")
    p.add_argument("--out", default="output")
    p.add_argument("--min-total", type=float, default=0.01,
                   help="Hide services below this total (USD)")
    args = p.parse_args(argv)

    rows = expensive_services(args.db, args.min_total)
    write_csv(rows, f"{args.out}/expensive_services.csv")
    write_chart(args.db, f"{args.out}/daily_cost.png")

    for r in rows:
        print(f"{r['service']:<42} ${r['total_usd']:>7.2f} {r['share_pct']:>5}%")
    print(f"\nWrote {args.out}/expensive_services.csv and {args.out}/daily_cost.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
