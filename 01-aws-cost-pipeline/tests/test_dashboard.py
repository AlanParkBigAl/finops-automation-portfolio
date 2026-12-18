import pytest

from src.dashboard import build_dashboard
from src.load import load


def _db(tmp_path, service="Amazon ElastiCache"):
    db = str(tmp_path / "c.db")
    load([
        {"date": "2026-12-01", "service": service, "cost": 0.5, "unit": "USD", "estimated": 0},
        {"date": "2026-12-02", "service": service, "cost": 0.4, "unit": "USD", "estimated": 1},
    ], db)
    return db


def test_dashboard_contains_totals_and_service(tmp_path):
    page = build_dashboard(_db(tmp_path))
    assert "Amazon ElastiCache" in page
    assert "$0.90" in page
    assert "<svg" in page


def test_service_names_are_escaped(tmp_path):
    page = build_dashboard(_db(tmp_path, service="<script>alert(1)</script>"))
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


def test_unverified_summary_is_not_shown(tmp_path):
    summary = tmp_path / "s.md"
    summary.write_text("> UNVERIFIED: numbers not in the data: $9\n\nInvented.", encoding="utf-8")
    assert "Invented" not in build_dashboard(_db(tmp_path), str(summary))


def test_empty_database_raises(tmp_path):
    db = str(tmp_path / "e.db")
    load([], db)
    with pytest.raises(ValueError):
        build_dashboard(db)

