# FinOps Automation Portfolio

Hands-on AWS cost and governance automation, built with Python, Boto3 and Terraform.

| Project | Status |
|---|---|
| [01-aws-cost-pipeline](01-aws-cost-pipeline/) | Done: Cost Explorer to SQLite, SQL trends, Price List estimate vs. actual, number-checked AI summary, HTML dashboard, tagged Terraform stack |
| [02-resource-inventory](02-resource-inventory/) | Done: EC2/S3 inventory and tag compliance checker |

**Start with `01-aws-cost-pipeline`**: it traces a real cost problem from detection to cleanup. `02-resource-inventory` is the companion tool that checks tag compliance, so the same problem is caught earlier.

## How the two projects fit together

- **Detection:** the cost pipeline shows where money went and how much of it was untagged.
- **Prevention:** the inventory checker flags resources missing `Owner` or `Environment` tags before they become mystery costs.
- **Communication:** the HTML dashboard and verified AI summary turn aggregated SQLite data into a plain-English report for non-engineers.

## Related work

Terraform projects: [EC2-examples](https://github.com/AlanParkBigAl/EC2-examples), [dynamodb-athena-export](https://github.com/AlanParkBigAl/dynamodb-athena-export)
