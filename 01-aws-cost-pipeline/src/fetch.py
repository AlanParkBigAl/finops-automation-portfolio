import hashlib
import json
import os
from datetime import date, timedelta

import boto3

CACHE_DIR = "raw_billing"  # already in .gitignore

EXCLUDE_CREDITS = {
    "Not": {
        "Dimensions": {
            "Key": "RECORD_TYPE",
            "Values": ["Credit", "Refund"],
        }
    }
}


def default_range(days: int = 30) -> tuple[str, str]:
    """Return (start, end) ISO dates. End is exclusive, so use tomorrow."""
    end = date.today() + timedelta(days=1)
    return (end - timedelta(days=days)).isoformat(), end.isoformat()


def _cache_path(params: dict) -> str:
    key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]
    return os.path.join(CACHE_DIR, f"ce_{key}.json")


def fetch_costs(start: str, end: str, group_by: str = "SERVICE",
                granularity: str = "DAILY", use_cache: bool = True,
                client=None) -> dict:
    """Fetch cost data (credits excluded), caching the raw response on disk."""
    params = {
        "TimePeriod": {"Start": start, "End": end},
        "Granularity": granularity,
        "Metrics": ["UnblendedCost"],
        "GroupBy": [{"Type": "DIMENSION", "Key": group_by}],
        "Filter": EXCLUDE_CREDITS,
    }
    path = _cache_path(params)

    if use_cache and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    ce = client or boto3.client("ce", region_name="us-east-1")
    pages, token = [], None
    while True:
        kwargs = {**params, **({"NextPageToken": token} if token else {})}
        resp = ce.get_cost_and_usage(**kwargs)
        pages.append(resp)
        token = resp.get("NextPageToken")
        if not token:
            break

    result = {"params": params, "pages": pages}
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    return result
