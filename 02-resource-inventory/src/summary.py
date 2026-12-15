from collections import Counter, defaultdict

STATUSES = ("compliant", "non_compliant", "unknown")


def summarize(results: list[dict]) -> dict:
    """Aggregate evaluated resources into compliance counts."""
    by_status = Counter(r["compliance"] for r in results)
    by_type: dict[str, Counter] = defaultdict(Counter)
    missing_by_tag: Counter = Counter()

    for r in results:
        by_type[r["resource_type"]][r["compliance"]] += 1
        missing_by_tag.update(r.get("missing_tags", []))

    # Unknown resources are excluded from the rate: we couldn't verify them.
    checked = by_status["compliant"] + by_status["non_compliant"]
    rate = round(100 * by_status["compliant"] / checked, 1) if checked else None

    return {
        "total": len(results),
        "by_status": {s: by_status[s] for s in STATUSES},
        "by_type": {t: {s: c[s] for s in STATUSES} for t, c in sorted(by_type.items())},
        "missing_by_tag": dict(missing_by_tag.most_common()),
        "compliance_rate": rate,
    }


def format_summary(summary: dict) -> str:
    """Render the summary as plain text for the terminal."""
    s = summary["by_status"]
    rate = summary["compliance_rate"]
    lines = [
        "Tag compliance summary",
        "======================",
        f"Total resources : {summary['total']}",
        f"Compliant       : {s['compliant']}",
        f"Non-compliant   : {s['non_compliant']}",
        f"Unknown         : {s['unknown']}  (tags could not be read)",
        f"Compliance rate : {'n/a' if rate is None else f'{rate}%'}",
        "",
        "By resource type",
    ]
    for rtype, c in summary["by_type"].items():
        lines.append(
            f"  {rtype:<4} compliant={c['compliant']} "
            f"non_compliant={c['non_compliant']} unknown={c['unknown']}"
        )
    lines += ["", "Most commonly missing tags"]
    if summary["missing_by_tag"]:
        lines += [f"  {tag}: {n}" for tag, n in summary["missing_by_tag"].items()]
    else:
        lines.append("  (none)")
    return "\n".join(lines)

