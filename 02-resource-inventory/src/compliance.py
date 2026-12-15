DEFAULT_REQUIRED_TAGS = ["Owner", "Environment"]


def find_missing_tags(resource: dict, required_tags: list[str] | None = None) -> list[str]:
    """Return required tag keys that are missing or empty, in the order required."""
    req = required_tags if required_tags is not None else DEFAULT_REQUIRED_TAGS
    tags = resource.get("tags", {})
    return [k for k in req if not str(tags.get(k) or "").strip()]


def evaluate_resources(resources: list[dict], required_tags: list[str] | None = None) -> list[dict]:
    """Attach compliance metadata to each resource dict."""
    results = []
    for res in resources:
        if str(res.get("tag_status", "ok")).startswith("error"):
            results.append({**res, "compliance": "unknown", "missing_tags": []})
            continue
        missing = find_missing_tags(res, required_tags)
        results.append({
            **res,
            "compliance": "compliant" if not missing else "non_compliant",
            "missing_tags": missing,
        })
    return results
