import argparse
import hashlib
import json
import os
import sqlite3
import sys

import boto3

CACHE_DIR = "raw_billing"  # already in .gitignore
HOURS_PER_MONTH = 730
ACTUAL_SERVICES = ("Amazon Elastic Compute Cloud - Compute", "EC2 - Other")


def _term_filters(fields: dict) -> list[dict]:
    return [{"Type": "TERM_MATCH", "Field": k, "Value": v} for k, v in fields.items()]


def _get_products(service_code: str, fields: dict, client=None, use_cache: bool = True) -> list[dict]:
    """Query the Price List API, caching the raw response on disk."""
    key = hashlib.sha256(json.dumps([service_code, fields], sort_keys=True).encode()).hexdigest()[:16]
    path = os.path.join(CACHE_DIR, f"price_{key}.json")

    if use_cache and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return [json.loads(item) for item in json.load(f)]

    pricing = client or boto3.client("pricing", region_name="us-east-1")
    items, token = [], None
    while True:
        kwargs = {"ServiceCode": service_code, "Filters": _term_filters(fields), "MaxResults": 100}
        if token:
            kwargs["NextToken"] = token
        resp = pricing.get_products(**kwargs)
        items.extend(resp.get("PriceList", []))
        token = resp.get("NextToken")
        if not token:
            break

    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(items, f)
    return [json.loads(item) for item in items]


def _on_demand_prices(product: dict) -> list[float]:
    prices = []
    for term in product.get("terms", {}).get("OnDemand", {}).values():
        for dim in term.get("priceDimensions", {}).values():
            usd = float(dim.get("pricePerUnit", {}).get("USD", "0"))
            if usd > 0:
                prices.append(usd)
    return prices


def _single_price(products: list[dict], what: str) -> float:
    prices = {p for prod in products for p in _on_demand_prices(prod)}
    if not prices:
        raise ValueError(f"No on-demand price found for {what}")
    if len(prices) > 1:
        raise ValueError(f"Ambiguous price for {what}: {sorted(prices)}. Tighten the filters.")
    return prices.pop()


def hourly_price(instance_type: str, region: str, operating_system: str = "Linux",
                 client=None, use_cache: bool = True) -> float:
    products = _get_products("AmazonEC2", {
        "productFamily": "Compute Instance",
        "instanceType": instance_type,
        "regionCode": region,
        "operatingSystem": operating_system,
        "tenancy": "Shared",
        "preInstalledSw": "NA",
        "capacitystatus": "Used",
    }, client, use_cache)
    return _single_price(products, f"{instance_type} in {region}")


def gb_month_price(volume_type: str, region: str, client=None, use_cache: bool = True) -> float:
    products = _get_products("AmazonEC2", {
        "productFamily": "Storage",
        "volumeApiName": volume_type,
        "regionCode": region,
    }, client, use_cache)
    # The API also returns Multi-AZ variants (e.g. ...MULTI_AZ_1.gp3) at a different price.
    # Keep only the standard single-AZ volume usage type.
    suffix = f"EBS:VolumeUsage.{volume_type}"
    standard = [
        p for p in products
        if p.get("product", {}).get("attributes", {}).get("usagetype", "").endswith(suffix)
    ]
    return _single_price(standard, f"{volume_type} storage in {region}")

def estimate(hourly: float, hours: float, volume_gb: float, gb_month: float) -> dict:
    """Estimate compute and storage cost for a run of `hours` hours."""
    compute = hourly * hours
    storage = gb_month * volume_gb * (hours / HOURS_PER_MONTH)
    return {
        "compute_usd": round(compute, 4),
        "storage_usd": round(storage, 4),
        "total_usd": round(compute + storage, 4),
    }


def actual_cost(db_path: str, start: str, end: str, services=ACTUAL_SERVICES) -> dict:
    """Sum recorded cost for the given services between start and end (inclusive)."""
    marks = ",".join("?" for _ in services)
    conn = sqlite3.connect(db_path)
    try:
        total, days, est = conn.execute(
            f"SELECT COALESCE(SUM(cost), 0), COUNT(DISTINCT date), COALESCE(SUM(estimated), 0) "
            f"FROM daily_costs WHERE date >= ? AND date <= ? AND service IN ({marks})",
            (start, end, *services),
        ).fetchone()
    finally:
        conn.close()
    return {"actual_usd": round(total, 4), "days": days, "estimated_rows": est}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Estimate lab stack cost and compare with actual")
    p.add_argument("--instance-type", default="t3.micro")
    p.add_argument("--region", default="ap-southeast-2")
    p.add_argument("--volume-type", default="gp3")
    p.add_argument("--volume-gb", type=float, default=8)
    p.add_argument("--hours", type=float, required=True, help="How long the stack ran")
    p.add_argument("--db", default="output/costs.db")
    p.add_argument("--from", dest="start", required=True, help="First date to compare (YYYY-MM-DD)")
    p.add_argument("--to", dest="end", required=True, help="Last date to compare (YYYY-MM-DD)")
    args = p.parse_args(argv)

    hourly = hourly_price(args.instance_type, args.region)
    gb_month = gb_month_price(args.volume_type, args.region)
    est = estimate(hourly, args.hours, args.volume_gb, gb_month)
    act = actual_cost(args.db, args.start, args.end)
    diff = act["actual_usd"] - est["total_usd"]

    print(f"{args.instance_type} in {args.region}: ${hourly}/hour on-demand (Linux)")
    print(f"{args.volume_type} storage: ${gb_month}/GB-month")
    print(f"\nEstimate for {args.hours:g} hours:")
    print(f"  compute  ${est['compute_usd']:.4f}")
    print(f"  storage  ${est['storage_usd']:.4f}")
    print(f"  total    ${est['total_usd']:.4f}")
    print(f"\nActual ({args.start} to {args.end}, EC2 compute + EC2-Other): ${act['actual_usd']:.4f}")
    print(f"Difference (actual - estimate): ${diff:+.4f}")
    if act["estimated_rows"]:
        print(f"Note: {act['estimated_rows']} of the actual rows are still marked estimated by AWS.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
