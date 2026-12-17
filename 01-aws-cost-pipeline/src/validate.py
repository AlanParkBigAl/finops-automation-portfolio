def validate(rows: list[dict]) -> tuple[list[dict], list[str]]:
    """Return (clean_rows, problems). Bad rows are dropped and reported."""
    clean, problems, seen = [], [], set()
    for i, r in enumerate(rows):
        if not r.get("service"):
            problems.append(f"row {i}: empty service")
            continue
        if r.get("unit") != "USD":
            problems.append(f"row {i}: unexpected unit {r.get('unit')}")
            continue
        if r["cost"] < -0.0001:
            problems.append(f"row {i}: negative cost {r['cost']} for {r['service']}")
            continue
        key = (r["date"], r["service"])
        if key in seen:
            problems.append(f"row {i}: duplicate {key}")
            continue
        seen.add(key)
        clean.append(r)
    return clean, problems
