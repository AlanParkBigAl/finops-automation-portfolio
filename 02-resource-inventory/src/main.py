import argparse
import os
import sys
from datetime import datetime, timezone

from botocore.exceptions import BotoCoreError, ClientError

from src.compliance import DEFAULT_REQUIRED_TAGS, evaluate_resources
from src.export import write_csv, write_sqlite
from src.inventory import get_ec2_instances, get_s3_buckets
from src.summary import format_summary, summarize


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Inventory EC2 instances and S3 buckets and check required tags (read-only)."
    )
    p.add_argument("--regions", nargs="+", default=None,
                   help="EC2 regions to scan (default: all enabled regions). S3 is always global.")
    p.add_argument("--required-tags", nargs="+", default=DEFAULT_REQUIRED_TAGS,
                   help="Tag keys every resource must have (case-sensitive).")
    p.add_argument("--output-dir", default="output", help="Where to write the CSV and SQLite files.")
    p.add_argument("--no-sqlite", action="store_true", help="Skip the SQLite snapshot.")
    p.add_argument("--fail-on-noncompliant", action="store_true",
                   help="Exit with code 1 if any resource is non-compliant (useful in CI).")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)

    try:
        resources = get_ec2_instances(args.regions) + get_s3_buckets()
    except (BotoCoreError, ClientError) as e:
        print(f"AWS error: {e}", file=sys.stderr)
        print("Check your credentials (aws sts get-caller-identity) and permissions.", file=sys.stderr)
        return 2

    results = evaluate_resources(resources, args.required_tags)

    os.makedirs(args.output_dir, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    csv_path = os.path.join(args.output_dir, f"compliance_{stamp}.csv")
    write_csv(results, csv_path)
    if not args.no_sqlite:
        write_sqlite(results, os.path.join(args.output_dir, "inventory.db"))

    summary = summarize(results)
    print(format_summary(summary))
    print(f"\nCSV written to {csv_path}")

    if args.fail_on_noncompliant and summary["by_status"]["non_compliant"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
