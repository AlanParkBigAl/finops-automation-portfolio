import csv
import sqlite3

from src.export import write_csv, write_sqlite
from src.summary import summarize, format_summary

SAMPLE = [
    {"resource_type": "EC2", "id": "i-1", "name": "web", "region": "ap-southeast-2",
     "state": "running", "tags": {"Owner": "sam", "Environment": "dev"},
     "tag_status": "ok", "compliance": "compliant", "missing_tags": []},
    {"resource_type": "EC2", "id": "i-2", "name": "", "region": "ap-southeast-2",
     "state": "stopped", "tags": {}, "tag_status": "ok",
     "compliance": "non_compliant", "missing_tags": ["Owner", "Environment"]},
    {"resource_type": "S3", "id": "b-1", "name": "b-1", "region": "us-east-1",
     "state": "active", "tags": {"Owner": "sam"}, "tag_status": "ok",
     "compliance": "non_compliant", "missing_tags": ["Environment"]},
    {"resource_type": "S3", "id": "b-2", "name": "b-2", "region": "unknown",
     "state": "active", "tags": {}, "tag_status": "error:AccessDenied",
     "compliance": "unknown", "missing_tags": []},
]


def test_summary_counts():
    s = summarize(SAMPLE)
    assert s["total"] == 4
    assert s["by_status"] == {"compliant": 1, "non_compliant": 2, "unknown": 1}
    assert s["by_type"]["EC2"] == {"compliant": 1, "non_compliant": 1, "unknown": 0}
    assert s["missing_by_tag"] == {"Environment": 2, "Owner": 1}


def test_rate_excludes_unknown():
    assert summarize(SAMPLE)["compliance_rate"] == 33.3  # 1 of 3 checked


def test_empty_input():
    s = summarize([])
    assert s["total"] == 0
    assert s["compliance_rate"] is None
    assert "n/a" in format_summary(s)


def test_format_contains_key_lines():
    text = format_summary(summarize(SAMPLE))
    assert "Total resources : 4" in text
    assert "Environment: 2" in text


def test_write_csv(tmp_path):
    path = tmp_path / "out.csv"
    write_csv(SAMPLE, str(path))
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert len(rows) == 4
    assert rows[1]["missing_tags"] == "Owner|Environment"
    assert rows[0]["tags"] == "Environment=dev|Owner=sam"


def test_csv_neutralises_formulas(tmp_path):
    evil = [{**SAMPLE[0], "name": "=HYPERLINK(\"http://x\")"}]
    path = tmp_path / "out.csv"
    write_csv(evil, str(path))
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert rows[0]["name"].startswith("'=")


def test_write_sqlite_appends_snapshots(tmp_path):
    path = tmp_path / "out.db"
    write_sqlite(SAMPLE, str(path), scanned_at="2026-12-15T00:00:00")
    write_sqlite(SAMPLE, str(path), scanned_at="2026-12-16T00:00:00")
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0] == 8
    n = conn.execute(
        "SELECT COUNT(*) FROM resources WHERE compliance='unknown' AND scanned_at LIKE '2026-12-16%'"
    ).fetchone()[0]
    assert n == 1
    conn.close()

