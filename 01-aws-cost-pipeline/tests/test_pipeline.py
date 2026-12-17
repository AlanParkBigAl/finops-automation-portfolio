import json
import sqlite3

from src.fetch import fetch_costs
from src.load import load
from src.transform import transform
from src.validate import validate

SAMPLE = "sample_data/example_ce_response_SYNTHETIC.json"


def _raw():
    with open(SAMPLE, encoding="utf-8") as f:
        return json.load(f)


def test_transform_flattens_and_converts_to_float():
    rows = transform(_raw())
    assert len(rows) == 5
    assert rows[0] == {"date": "2026-12-01", "service": "Amazon ElastiCache",
                       "cost": 0.41, "unit": "USD", "estimated": 0}
    assert rows[-1]["estimated"] == 1


def test_validate_drops_bad_rows():
    rows = [
        {"date": "d1", "service": "A", "cost": 1.0, "unit": "USD", "estimated": 0},
        {"date": "d1", "service": "A", "cost": 2.0, "unit": "USD", "estimated": 0},
        {"date": "d2", "service": "", "cost": 1.0, "unit": "USD", "estimated": 0},
        {"date": "d3", "service": "B", "cost": -5.0, "unit": "USD", "estimated": 0},
        {"date": "d4", "service": "C", "cost": 1.0, "unit": "EUR", "estimated": 0},
    ]
    clean, problems = validate(rows)
    assert len(clean) == 1
    assert len(problems) == 4


def test_load_upserts(tmp_path):
    db = str(tmp_path / "c.db")
    rows = transform(_raw())
    load(rows, db)
    rows[0]["cost"] = 9.99          # AWS corrected an estimate
    load(rows, db)
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM daily_costs").fetchone()[0] == 5
    assert conn.execute(
        "SELECT cost FROM daily_costs WHERE date='2026-12-01' AND service='Amazon ElastiCache'"
    ).fetchone()[0] == 9.99
    conn.close()


class FakeCE:
    def __init__(self):
        self.calls = 0

    def get_cost_and_usage(self, **kwargs):
        self.calls += 1
        return _raw()["pages"][0]


def test_fetch_uses_cache(tmp_path, monkeypatch):
    monkeypatch.setattr("src.fetch.CACHE_DIR", str(tmp_path))
    fake = FakeCE()
    fetch_costs("2026-12-01", "2026-12-04", client=fake)
    fetch_costs("2026-12-01", "2026-12-04", client=fake)
    assert fake.calls == 1   # second call served from disk, no $0.01 charge
