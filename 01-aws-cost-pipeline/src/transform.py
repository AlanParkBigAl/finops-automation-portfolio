def transform(raw: dict) -> list[dict]:
    """Flatten Cost Explorer JSON into one row per (date, service)."""
    rows = []
    for page in raw.get("pages", []):
        for period in page.get("ResultsByTime", []):
            day = period["TimePeriod"]["Start"]
            estimated = bool(period.get("Estimated", False))
            for group in period.get("Groups", []):
                metric = group["Metrics"]["UnblendedCost"]
                rows.append({
                    "date": day,
                    "service": (group["Keys"][0] or "").strip(),
                    "cost": float(metric["Amount"]),  # API returns strings
                    "unit": metric.get("Unit", "USD"),
                    "estimated": int(estimated),
                })
    return rows
