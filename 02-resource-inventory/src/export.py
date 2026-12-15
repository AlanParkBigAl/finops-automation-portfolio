import csv
import json
import sqlite3
from datetime import datetime, timezone

CSV_FIELDS = [
    "resource_type", "id", "name", "region", "state",
    "compliance", "missing_tags", "tag_status", "tags",
]


def _safe(value: str) -> str:
    """Stop spreadsheets from treating tag text as a formula (CSV injection)."""
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def _row(res: dict) -> dict:
    tags = res.get("tags", {})
    return {
        "resource_type": res.get("resource_type", ""),
        "id": res.get("id", ""),
        "name": _safe(str(res.get("name", ""))),
        "region": res.get("region", ""),
        "state": res.get("state", ""),
        "compliance": res.get("compliance", ""),
        "missing_tags": "|".join(res.get("missing_tags", [])),
        "tag_status": res.get("tag_status", "ok"),
        "tags": _safe("|".join(f"{k}={v}" for k, v in sorted(tags.items()))),
    }


def write_csv(results: list[dict], path: str) -> None:
    """Write evaluated resources to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for res in results:
            writer.writerow(_row(res))


def write_sqlite(results: list[dict], path: str, scanned_at: str | None = None) -> None:
    """Append evaluated resources to a SQLite table, stamped with the scan time."""
    scanned_at = scanned_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn = sqlite3.connect(path)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS resources (
                scanned_at TEXT, resource_type TEXT, id TEXT, name TEXT,
                region TEXT, state TEXT, compliance TEXT,
                missing_tags TEXT, tag_status TEXT, tags_json TEXT
            )
        """)
        conn.executemany(
            "INSERT INTO resources VALUES (?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    scanned_at, r.get("resource_type"), r.get("id"), r.get("name"),
                    r.get("region"), r.get("state"), r.get("compliance"),
                    "|".join(r.get("missing_tags", [])), r.get("tag_status", "ok"),
                    json.dumps(r.get("tags", {}), sort_keys=True),
                )
                for r in results
            ],
        )
        conn.commit()
    finally:
        conn.close()
