import boto3
import pytest
from moto import mock_aws

from src.inventory import get_ec2_instances, get_s3_buckets


@pytest.fixture(autouse=True)
def aws_env(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.delenv("AWS_PROFILE", raising=False)


@mock_aws
def test_ec2_filters_terminated_and_reads_tags():
    ec2 = boto3.client("ec2", region_name="us-east-1")
    ami = ec2.describe_images()["Images"][0]["ImageId"]

    tagged = ec2.run_instances(
        ImageId=ami, MinCount=1, MaxCount=1,
        TagSpecifications=[{"ResourceType": "instance",
                            "Tags": [{"Key": "Owner", "Value": "sam"}]}],
    )["Instances"][0]["InstanceId"]
    dead = ec2.run_instances(ImageId=ami, MinCount=1, MaxCount=1)["Instances"][0]["InstanceId"]
    ec2.terminate_instances(InstanceIds=[dead])

    result = get_ec2_instances(regions=["us-east-1"])
    ids = [r["id"] for r in result]

    assert tagged in ids
    assert dead not in ids
    assert result[0]["tags"]["Owner"] == "sam"


@mock_aws
def test_s3_untagged_bucket_is_not_an_error():
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="untagged-bucket")

    result = get_s3_buckets()

    assert result[0]["tags"] == {}
    assert result[0]["tag_status"] == "ok"
    assert result[0]["region"] == "us-east-1"


@mock_aws
def test_s3_non_default_region_and_tags():
    s3 = boto3.client("s3", region_name="ap-southeast-2")
    s3.create_bucket(
        Bucket="syd-bucket",
        CreateBucketConfiguration={"LocationConstraint": "ap-southeast-2"},
    )
    s3.put_bucket_tagging(
        Bucket="syd-bucket",
        Tagging={"TagSet": [{"Key": "Owner", "Value": "sam"}]},
    )

    result = get_s3_buckets()

    assert result[0]["region"] == "ap-southeast-2"
    assert result[0]["tags"] == {"Owner": "sam"}
