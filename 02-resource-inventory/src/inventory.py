import boto3
from botocore.exceptions import ClientError


def get_enabled_regions() -> list[str]:
    """Return all enabled AWS regions for the current account."""
    ec2 = boto3.client("ec2", region_name="us-east-1")
    resp = ec2.describe_regions(AllRegions=False)
    return [r["RegionName"] for r in resp.get("Regions", [])]


def get_ec2_instances(regions: list[str] | None = None) -> list[dict]:
    """Return non-terminated EC2 instances across the given (or all enabled) regions."""
    target_regions = regions or get_enabled_regions()
    instances = []

    for region in target_regions:
        ec2 = boto3.client("ec2", region_name=region)
        for page in ec2.get_paginator("describe_instances").paginate():
            for reservation in page.get("Reservations", []):
                for inst in reservation.get("Instances", []):
                    state = inst.get("State", {}).get("Name", "unknown")
                    if state == "terminated":
                        continue
                    tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}
                    instances.append({
                        "resource_type": "EC2",
                        "id": inst["InstanceId"],
                        "name": tags.get("Name", ""),
                        "region": region,
                        "state": state,
                        "tags": tags,
                        "tag_status": "ok",
                    })
    return instances


def get_s3_buckets() -> list[dict]:
    """Return all S3 buckets with region and tags."""
    s3 = boto3.client("s3", region_name="us-east-1")
    clients: dict = {}
    buckets = []

    for bucket in s3.list_buckets().get("Buckets", []):
        name = bucket["Name"]
        region, tags, tag_status = "unknown", {}, "ok"

        try:
            loc = s3.get_bucket_location(Bucket=name).get("LocationConstraint")
            region = "eu-west-1" if loc == "EU" else (loc or "us-east-1")

            if region not in clients:
                clients[region] = boto3.client("s3", region_name=region)
            resp = clients[region].get_bucket_tagging(Bucket=name)
            tags = {t["Key"]: t["Value"] for t in resp.get("TagSet", [])}
        except ClientError as e:
            code = e.response["Error"]["Code"]
            if code != "NoSuchTagSet":
                tag_status = f"error:{code}"   # could not verify, not the same as untagged

        buckets.append({
            "resource_type": "S3",
            "id": name,
            "name": name,
            "region": region,
            "state": "active",
            "tags": tags,
            "tag_status": tag_status,
        })
    return buckets
