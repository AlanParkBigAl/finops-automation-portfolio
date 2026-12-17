import csv

from src.load import load
from src.report import daily_totals, expensive_services, write_chart, write_csv


def _db(tmp_path):
    db = str(tmp_path / "t.db")
    load([
        {"date": "2026-12-01", "service": "A", "cost": 3.0, "unit": "USD", "estimated": 0},
        {"date": "2026-12-01", "service": "B", "cost": 1.0, "unit": "USD", "estimated": 0},
        {"date": "2026-12-02", "service": "A", "cost": 1.0, "unit": "USD", "estimated": 1},
        {"date": "2026-12-02", "service": "C", "cost": 0.001, "unit": "USD", "estimated": 1},
    ], db)
    return db


def test_ranking_and_shares(tmp_path):
    rows = expensive_services(_db(tmp_path))
    assert [r["service"] for r in rows] == ["A", "B", "C"]
    assert rows[0]["total_usd"] == 4.0
    assert rows[0]["share_pct"] == 80.0
    assert rows[-1]["cumulative_pct"] == 100.0


def test_min_total_hides_small_services(tmp_path):
    rows = expensive_services(_db(tmp_path), min_total=0.01)
    assert [r["service"] for r in rows] == ["A", "B"]


def test_csv_written(tmp_path):
    rows = expensive_services(_db(tmp_path))
    path = tmp_path / "out" / "r.csv"
    write_csv(rows, str(path))
    got = list(csv.DictReader(open(path, encoding="utf-8")))
    assert got[0]["service"] == "A"


def test_daily_totals_flags_estimated(tmp_path):
    d = daily_totals(_db(tmp_path))
    assert d[0][2] == 0 and d[1][2] == 1


def test_chart_file_created(tmp_path):
    path = tmp_path / "c.png"
    write_chart(_db(tmp_path), str(path))
    assert path.stat().st_size > 1000
