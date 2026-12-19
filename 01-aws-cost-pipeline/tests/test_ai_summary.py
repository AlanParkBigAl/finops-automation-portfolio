import json

from src.ai_summary import build_facts, check_numbers, main
from src.load import load


def _db(tmp_path):
    db = str(tmp_path / "c.db")
    rows = []
    for i in range(1, 11):
        rows.append({"date": f"2026-12-{i:02d}", "service": "Big", "cost": 1.0, "unit": "USD", "estimated": 0})
    for i in range(11, 14):
        rows.append({"date": f"2026-12-{i:02d}", "service": "Big", "cost": 0.1, "unit": "USD", "estimated": 1})
        rows.append({"date": f"2026-12-{i:02d}", "service": "Small", "cost": 0.05, "unit": "USD", "estimated": 1})
    load(rows, db)
    return db


def test_facts_are_aggregates_only(tmp_path):
    facts = build_facts(_db(tmp_path))
    assert facts["top_services"][0]["service"] == "Big"
    assert facts["recent_change_pct"] < 0
    assert facts["estimated_days_in_period"] == 3
    assert "024" not in json.dumps(facts)  # no account-style identifiers


def test_check_accepts_numbers_from_the_facts(tmp_path):
    facts = build_facts(_db(tmp_path))
    top = facts["top_services"][0]
    text = f"Big cost ${top['total_usd']}, or {top['share_pct']}% of spend."
    assert check_numbers(text, facts) == []


def test_check_flags_invented_numbers(tmp_path):
    facts = build_facts(_db(tmp_path))
    bad = check_numbers("Spend was $999.99, up 77.7%.", facts)
    assert "$999.99" in bad and "77.7%" in bad


def test_main_returns_1_and_marks_unverified(tmp_path):
    db = _db(tmp_path)
    code = main(["--db", db, "--out", str(tmp_path)], complete=lambda prompt: "Costs hit $999.99.")
    assert code == 1
    assert "UNVERIFIED" in (tmp_path / "ai_summary.md").read_text(encoding="utf-8")


def test_check_accepts_negative_change(tmp_path):
    facts = build_facts(_db(tmp_path))
    assert facts["recent_change_pct"] < 0
    assert check_numbers(f"A change of {facts['recent_change_pct']}%.", facts) == []
