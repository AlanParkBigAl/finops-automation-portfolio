# AWS Cost Data Pipeline

A Python/Boto3 pipeline that pulls AWS cost data from Cost Explorer, cleans and validates it, stores it in SQLite, runs SQL trend queries and writes a CSV report of expensive services. A small Terraform stack deploys consistently tagged resources to test tag-based cost allocation.

![Daily cost chart](docs/daily-cost-chart.png)

## The story behind it

My account's spend sat at about $0.55 a day. Cost Explorer showed it was almost entirely an idle ElastiCache cluster and an Aurora database left over from earlier experiments. Neither had an `Owner` or `Project` tag, so nothing flagged them. I built this pipeline to find that kind of waste, deleted the resources, and used the data to confirm the drop.

| Service | 30-day total | Share |
|---|---|---|
| Amazon ElastiCache | $12.60 | 84.4% |
| Amazon RDS | $2.18 | 14.6% |
| Everything else | under $0.15 | about 1% |

![Expensive services](docs/expensive-services-csv.png)

## How it works

```
Cost Explorer -> fetch.py (cached) -> transform.py -> validate.py -> load.py (SQLite) -> SQL + report.py
```

| Step | File | What it does |
|---|---|---|
| Fetch | `src/fetch.py` | Calls `get_cost_and_usage` grouped by service, credits and refunds excluded, with pagination. Caches each response to `raw_billing/` so repeat runs are free. |
| Transform | `src/transform.py` | Flattens the nested JSON to one row per day and service. Converts the string amounts to floats. |
| Validate | `src/validate.py` | Rejects empty services, non-USD units, negative costs and duplicates, and reports each reason. |
| Load | `src/load.py` | Upserts into SQLite, so days that AWS revises later are updated, not duplicated. |
| Analyse | `sql/trends.sql` | Top services, daily totals with a 7-day moving average, and before/after comparison. |
| Report | `src/report.py` | Expensive-services CSV with share and cumulative share, plus a daily chart. |

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r ../requirements.txt
export AWS_PROFILE=<read-only-profile>

python -m src.pipeline --days 30     # one API call (about $0.01), then cached
python -m src.run_report             # writes output/expensive_services.csv and daily_cost.png
sqlite3 -header -column output/costs.db < sql/trends.sql
```

Each uncached Cost Explorer request costs about $0.01. A different `--days` value is a different request. Use `--no-cache` to force a refresh.

## Results

The pipeline reconciles with the console. For December, ElastiCache came out at $6.36, matching Cost Explorer exactly. Small differences on the most recent days are AWS revising its estimates.

Daily spend held near $0.55 until Dec 13, then dropped about 85% once the ElastiCache cluster was removed:

![Daily totals and moving average](docs/sql-trends.png)

Average daily cost per service before and after the drop:

![Before and after](docs/sql-before-after.png)

First pipeline run, with 83 rows loaded and 0 rejected:

![First run](docs/pipeline-first-run.png)

## Tagged infrastructure (Terraform)

`terraform/` deploys one `t3.micro` instance and one S3 bucket in `ap-southeast-2`. The AWS provider's `default_tags` stamps `Owner`, `Environment` and `Project` on everything, and the root volume is tagged explicitly so its EBS cost can be split by tag too. The instance has no public IPv4 address, to avoid the hourly charge.

![Terraform state](docs/terraform-deployed.png)
![Volume tags](docs/volume-tags.png)

My tag compliance checker from [`02-resource-inventory`](../02-resource-inventory/) scanned the stack and found every resource compliant:

![Scan of the Terraform stack](docs/scan-terraform-stack.png)

After activating the tags for cost allocation, Cost Explorer could group by project. The `finops-lab` stack appeared as its own line within hours, while $7.53 of the earlier $7.63 sat under "No tag key: Project". That untagged spend is why the idle resources went unnoticed.

![Cost allocation tags](docs/cost-allocation-tags.png)
![Cost by project tag](docs/cost-by-project-tag.png)

The stack was destroyed after testing, and the scanner confirmed it was gone.

## Cost safety

- Two AWS Budgets: a $10 monthly budget with alerts at 85% and 100%, and a $1 zero-spend budget.
- Separate IAM users: a read-only one for the pipeline and scanner, and a deploy user used only for Terraform.
- Minimal resources, destroyed after use.

![Budgets](docs/budgets.png)

## Design decisions

- **Credits and refunds are excluded** so the data shows gross usage. My account's credits were covering the bill, which hid the real spend in the default view.
- **Responses are cached** by a hash of the request parameters, and tests use a fake client, so they never call AWS.
- **Upsert, not append.** Cost Explorer revises recent days, so the latest value replaces the earlier estimate.
- **Validation drops, not repairs.** A negative cost with credits excluded means something unexpected, so the row is rejected and reported.
- **Synthetic sample data** in `sample_data/` is clearly labelled and invented.

## Limitations

- **Reporting delay.** Cost data lags by about a day, and recent days are marked estimated and can change.
- **No per-instance costs.** A basic Cost Explorer query groups by service, region or active tag. Resource-level data needs extra opt-in settings, so this project doesn't claim exact per-instance costs.
- **Tags aren't retroactive.** Tag grouping only covers costs after activation on Dec 16, so earlier spend appears as untagged.
- **Gross usage, not the invoice.** Credits are excluded, so figures are not what was billed.
- **The before/after query uses a fixed date.** The drop is first visible on Dec 14, and the "after" period includes partial days and my short-lived test stack.
- **Cost Explorer calls cost about $0.01 each.**

## Tests

```bash
python -m pytest -v
```

Nine tests cover transform, validation, upsert, cache behaviour, report ranking and chart output. None call AWS.
