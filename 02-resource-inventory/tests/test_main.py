import csv
import glob

import boto3
import pytest
from moto import mock_aws

from src.main import main


@pytest.fixture(autouse=True)
def aws_env(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.delenv("AWS_PROFILE", raising=False)


@mock_aws
def test_main_writes_csv_and_flags_noncompliant(tmp_path, capsys):
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="untagged-bucket")

    code = main(["--regions", "us-east-1", "--output-dir", str(tmp_path),
                 "--fail-on-noncompliant"])

    assert code == 1
    files = glob.glob(str(tmp_path / "compliance_*.csv"))
    assert len(files) == 1
    rows = list(csv.DictReader(open(files[0], encoding="utf-8")))
    assert rows[0]["compliance"] == "non_compliant"
    assert (tmp_path / "inventory.db").exists()
    assert "Tag compliance summary" in capsys.readouterr().out


@mock_aws
def test_main_returns_zero_without_flag(tmp_path):
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="untagged-bucket")
    assert main(["--regions", "us-east-1", "--output-dir", str(tmp_path)]) == 0

