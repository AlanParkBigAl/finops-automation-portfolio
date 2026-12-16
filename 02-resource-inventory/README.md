# AWS Resource Inventory and Tag Compliance Checker

A read-only Python/Boto3 tool that inventories EC2 instances and S3 buckets,
checks them against a list of required tags, and produces a CSV report, a
SQLite history and a compliance summary.

## What it does

- Lists non-terminated EC2 instances across one region or all enabled regions
- Lists S3 buckets, resolving each bucket's region
- Collects tags and flags resources missing required ones (default: `Owner`, `Environment`)
- Writes a timestamped CSV and appends a snapshot to SQLite
- Prints a summary by status, resource type and missing tag

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r ../requirements.txt
export AWS_PROFILE=<your-profile>
python -m src.main --regions ap-southeast-2
```

| Option | Meaning |
|---|---|
| `--regions` | EC2 regions to scan (default: all enabled). S3 is always global. |
| `--required-tags` | Tag keys every resource must have (default: `Owner Environment`) |
| `--output-dir` | Where files are written (default: `output/`) |
| `--no-sqlite` | Skip the SQLite snapshot |
| `--fail-on-noncompliant` | Exit with code 1 if anything is non-compliant (for CI) |

Exit codes: `0` success, `1` non-compliant found (with the flag above), `2` AWS or credentials error.

## IAM permissions

The tool never writes to AWS. It needs only:

`ec2:DescribeRegions`, `ec2:DescribeInstances`, `s3:ListAllMyBuckets`,
`s3:GetBucketLocation`, `s3:GetBucketTagging`

(The AWS managed `ReadOnlyAccess` policy covers these.)

## Design decisions

- **Case-sensitive tag keys.** `owner` does not satisfy `Owner`.
- **Empty or whitespace values count as missing.**
- **Unknown is separate from non-compliant.** If a bucket's tags can't be read
  (for example `AccessDenied`), it is marked `unknown`. A permissions problem
  shouldn't make the estate look worse than it is. Unknown resources are
  excluded from the compliance rate.
- **Terminated instances are skipped.**
- **Untagged S3 buckets are not errors.** `NoSuchTagSet` is treated as "no tags".
- **SQLite appends snapshots**, so repeated runs build a history.
- **CSV safety.** Values starting with `=`, `+`, `-` or `@` are prefixed so
  spreadsheets don't run them as formulas. Multi-value fields use `|` as the
  separator so they don't split columns.

## Example output

Before and after adding the missing tags to a bucket:

![Real run summary](docs/real-run-summary.png)


![After fix](docs/real-run-after-fix.png)

CSV report:

![CSV report](docs/csv-report.png)

SQLite history across two runs:

![SQLite snapshots](docs/sqlite-snapshots.png)

A synthetic example file is in [`sample_data/`](sample_data/).

## Tests

Tests use [moto](https://github.com/getmoto/moto) to mock AWS, so they make no
real API calls.

```bash
python -m pytest -v
```

![Tests passing](docs/pytest-passing.png)

## Limitations

- Covers EC2 instances and S3 buckets only
- Checks that tags exist and are non-empty, not that values are valid
- Scans only regions enabled for the account
