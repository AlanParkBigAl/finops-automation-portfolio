import csv
import os
import sqlite3

import matplotlib
matplotlib.use("Agg")  # no display needed
import matplotlib.pyplot as plt


def expensive_services(db_path: str, min_total: float = 0.0) -> list[dict]:
    """Return services ranked by total spend, with share of total and a cumulative share."""
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT service, SUM(cost) FROM daily_costs GROUP BY service ORDER BY SUM(cost) DESC"
        ).fetchall()
    finally:
        conn.close()

    grand = sum(r[1] for r in rows)
    out, running = [], 0.0
    for service, total in rows:
        if total < min_total:
            continue
        running += total
        out.append({
            "service": service,
            "total_usd": round(total, 2),
            "share_pct": round(100 * total / grand, 1) if grand else 0.0,
            "cumulative_pct": round(100 * running / grand, 1) if grand else 0.0,
        })
    return out


def write_csv(rows: list[dict], path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["service", "total_usd", "share_pct", "cumulative_pct"])
        w.writeheader()
        w.writerows(rows)


def daily_totals(db_path: str) -> list[tuple[str, float, int]]:
    """Return (date, total cost, any_estimated) per day."""
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            "SELECT date, SUM(cost), MAX(estimated) FROM daily_costs GROUP BY date ORDER BY date"
        ).fetchall()
    finally:
        conn.close()


def write_chart(db_path: str, path: str) -> None:
    data = daily_totals(db_path)
    if not data:
        raise ValueError("no data to chart")
    dates = [d[0][5:] for d in data]  # MM-DD
    totals = [d[1] for d in data]
    colours = ["#f4b183" if d[2] else "#4472c4" for d in data]  # orange = estimated

    fig, ax = plt.subplots(figsize=(10, 4))
    ax.bar(dates, totals, color=colours)
    ax.set_title("Daily AWS cost (credits excluded); orange = estimated")
    ax.set_ylabel("USD")
    step = max(1, len(dates) // 12)
    ax.set_xticks(range(0, len(dates), step))
    ax.set_xticklabels(dates[::step], rotation=45)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
