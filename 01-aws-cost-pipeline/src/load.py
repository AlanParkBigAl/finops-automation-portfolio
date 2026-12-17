import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS daily_costs (
    date TEXT, service TEXT, cost REAL, unit TEXT, estimated INTEGER,
    PRIMARY KEY (date, service)
)
"""


def load(rows: list[dict], db_path: str) -> int:
    """Upsert rows. Re-runs refresh estimated days instead of duplicating."""
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(SCHEMA)
        conn.executemany(
            "INSERT OR REPLACE INTO daily_costs VALUES (?,?,?,?,?)",
            [(r["date"], r["service"], r["cost"], r["unit"], r["estimated"]) for r in rows],
        )
        conn.commit()
        return len(rows)
    finally:
        conn.close()
