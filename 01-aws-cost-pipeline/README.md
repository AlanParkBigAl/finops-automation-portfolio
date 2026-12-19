# AWS Cost Data Pipeline

A Python/Boto3 pipeline that pulls AWS cost data from Cost Explorer, cleans and validates it, stores it in SQLite, runs SQL trend queries and writes a CSV report of expensive services. A small Terraform stack deploys consistently tagged resources to test tag-based cost allocation.

![Daily cost chart](docs/daily-cost-chart.png)

## The story behind it

My account's spend sat at about $0.55 a day. Cost Explorer showed it was almost entirely an idle ElastiCache cluster and an Aurora database left over from earlier experiments. Neither had an `Owner` or `Project` tag, so nothing flagged them. I built this pipeline to find that kind of waste, deleted the resources, and used the data to confirm the drop.

| Service | 30-day total | Share |
|---|---|---|
| Amazon ElastiCache | $12.60 | 82.6% |
| Amazon RDS | $2.18 | 14.3% |
| Everything else | about $0.47 | 3.1% |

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
| Estimate | `src/pricing_estimate.py` | Queries the AWS Price List API (`us-east-1` endpoint, cached in `raw_billing/`) for t3.micro hourly and gp3 storage rates, filters out Multi-AZ variants, and compares against SQLite actuals. |
| Summarise |	`src/ai_summary.py` |	Sends only aggregated SQLite facts (no raw rows or account IDs) to the Anthropic API, then checks every $ and % figure against the input facts before writing output/ai_summary.md. |
| Dashboard | `src/dashboard.py` | Generates a self-contained HTML/SVG report (output/dashboard.html) with light/dark mode, daily spend bars, service shares, and the verified AI summary. |

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r ../requirements.txt
export AWS_PROFILE=<read-only-profile>

python -m src.pipeline --days 30     # one API call (about $0.01), then cached
python -m src.run_report             # writes output/expensive_services.csv and daily_cost.png
sqlite3 -header -column output/costs.db < sql/trends.sql

python -m src.pricing_estimate --hours 23 --from 2026-12-16 --to 2026-12-17
export ANTHROPIC_API_KEY="<set-in-shell-only>"
python -m src.ai_summary --save-docs
python -m src.dashboard              # writes output/dashboard.html
```

Each uncached Cost Explorer request costs about $0.01. A different `--days` value is a different request. Use `--no-cache` to force a refresh. Keep `ANTHROPIC_API_KEY` in your shell environment only, never in the repo.

## Results

The pipeline reconciles with the console. For December, ElastiCache came out at $6.36, matching Cost Explorer exactly. Small differences on the most recent days are AWS revising its estimates.

Daily spend held near $0.55 until Dec 13, then dropped about 85% once the ElastiCache cluster was removed:

![Daily totals and moving average](docs/sql-trends.png)

Average daily cost per service before and after the drop:

![Before and after](docs/sql-before-after.png)

First pipeline run, with 83 rows loaded and 0 rejected:

![First run](docs/pipeline-first-run.png)

## Pricing, AI summary, and dashboard

### Price List estimate vs. actual (`src/pricing_estimate.py`) #

Looks up t3.micro on-demand Linux pricing ($0.0132/hour) and gp3 EBS pricing ($0.096/GB-month) in ap-southeast-2 via the AWS Price List API (cached locally in raw_billing/). The API returned two gp3 prices for Sydney (standard single-AZ and Multi-AZ at $0.192/GB-month). The script refuses ambiguous matches instead of guessing, and filters to the standard EBS:VolumeUsage.gp3 usage type.

For an approximate 23-hour lab run on an 8 GB root volume (output saved in docs/estimate-vs-actual.txt):
| Metric | Amount | Notes |
|---|---|---|
| Estimate (23 hours)	| $0.3278	| $0.3036 compute + $0.0242 storage |
| Actual (2026-12-16 to 2026-12-17) | $0.3254 |	EC2 - Compute + EC2 - Other |
| Difference (actual - estimate) | -$0.0024 | Under 1%; 4 actual rows still flagged estimated by |

The 23-hour runtime is approximate (a one-hour shift changes the estimate by about 1.4 cents), so the honest takeaway is that list-price estimate and actual spend agree to within a few cents.

### Number-checked AI summary (`src/ai_summary.py`)

![AI summary run](docs/ai-summary-run.png)

Aggregates SQLite totals, top services, 3-day recent vs. 14-day baseline daily averages, and estimated-day counts—sending no raw billing rows or account IDs. Every `$` amount and `%` figure in the LLM output is checked against the input facts before writing `output/ai_summary.md` (if any number is unverified, it prepends > UNVERIFIED: and exits with code 1). It also logs non-end_turn stop reasons to catch truncated replies. Sample artifacts are in `docs/ai_prompt.txt`, `docs/ai_input_sample.json`, and `docs/ai_summary_sample.md`.

### Self-contained HTML dashboard (`src/dashboard.py`)

Generates `output/dashboard.html` with zero JavaScript or external libraries, automatic light/dark mode, inline SVG daily spend bars, service share rows, and the verified AI summary when present.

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
- **Fail loudly on ambiguous pricing** Multiple matching Price List entries raise a ValueError instead of silently picking a value.
- **Upsert, not append.** Cost Explorer revises recent days, so the latest value replaces the earlier estimate.
- **Validation drops, not repairs.** A negative cost with credits excluded means something unexpected, so the row is rejected and reported.
- **Synthetic sample data** in `sample_data/` is clearly labelled and invented.

## Limitations

- **Reporting delay and estimated month.** Cost data lags by about a day, and AWS flags the entire current month as estimated until the invoice finalizes (so the dashboard reads "Days flagged estimated by AWS").
- **No per-instance costs.** A basic Cost Explorer query groups by service, region or active tag. Resource-level data needs extra opt-in settings, so this project doesn't claim exact per-instance costs.
- **No untagged share on the HTML dashboard.** daily_costs is grouped by service rather than tags, so tag-split views stay in Cost Explorer and the inventory checker.
- **Tags aren't retroactive.** Tag grouping only covers costs after activation on Dec 16, so earlier spend appears as untagged.
- **Gross usage, not the invoice.** Credits are excluded, so figures are not what was billed.
- **The before/after query uses a fixed date.** The drop is first visible on Dec 14, and the "after" period includes partial days and my short-lived test stack.
- **Cost Explorer calls cost about $0.01 each.**
- **The AI number check verifies figures, not wording.** It confirms every $ and % value exists in the input (ignoring sign), but it cannot catch omissions or a wrong direction such as "rose" instead of "fell", so I read each summary before using it.

## Tests

```bash
python -m pytest -v
```

24 tests cover transform, validation, upsert, cache behaviour, report ranking, chart output, Price List filtering/caching (`test_pricing.py`), AI fact aggregation and number verification (`test_ai_summary.py`), and HTML dashboard rendering/escaping (`test_dashboard.py`). None call AWS or the LLM API.
