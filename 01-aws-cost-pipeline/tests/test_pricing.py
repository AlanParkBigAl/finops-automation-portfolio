import json

import pytest

from src.load import load
from src.pricing_estimate import actual_cost, estimate, gb_month_price, hourly_price


def _product(*prices, usagetype=None):
    dims = {f"d{i}": {"unit": "Hrs", "pricePerUnit": {"USD": str(p)}} for i, p in enumerate(prices)}
    doc = {"terms": {"OnDemand": {"t1": {"priceDimensions": dims}}}}
    if usagetype:
        doc["product"] = {"attributes": {"usagetype": usagetype}}
    return json.dumps(doc)


class FakePricing:
    def __init__(self, *price_lists):
        self.calls = 0
        self._lists = list(price_lists)

    def get_products(self, **kwargs):
        self.calls += 1
        return {"PriceList": self._lists[min(self.calls - 1, len(self._lists) - 1)]}


@pytest.fixture(autouse=True)
def tmp_cache(tmp_path, monkeypatch):
    monkeypatch.setattr("src.pricing_estimate.CACHE_DIR", str(tmp_path / "cache"))


def test_hourly_price_parses_string_amount():
    fake = FakePricing([_product(0.0132)])
    assert hourly_price("t3.micro", "ap-southeast-2", client=fake) == 0.0132


def test_storage_price_ignores_multi_az_variant():
    fake = FakePricing([
        _product(0.192, usagetype="APS2-EBS:VolumeUsage.MULTI_AZ_1.gp3"),
        _product(0.096, usagetype="APS2-EBS:VolumeUsage.gp3"),
    ])
    assert gb_month_price("gp3", "ap-southeast-2", client=fake) == 0.096


def test_conflicting_standard_prices_are_still_rejected():
    fake = FakePricing([
        _product(0.096, usagetype="APS2-EBS:VolumeUsage.gp3"),
        _product(0.100, usagetype="APS2-EBS:VolumeUsage.gp3"),
    ])
    with pytest.raises(ValueError, match="Ambiguous"):
        gb_month_price("gp3", "ap-southeast-2", client=fake)


def test_pricing_responses_are_cached():
    fake = FakePricing([_product(0.0132)])
    hourly_price("t3.micro", "ap-southeast-2", client=fake)
    hourly_price("t3.micro", "ap-southeast-2", client=fake)
    assert fake.calls == 1


def test_estimate_math():
    est = estimate(hourly=0.01, hours=100, volume_gb=8, gb_month=0.73)
    assert est["compute_usd"] == pytest.approx(1.0)
    assert est["storage_usd"] == pytest.approx(0.8)
    assert est["total_usd"] == pytest.approx(1.8)


def test_actual_cost_sums_only_requested_services_and_dates(tmp_path):
    db = str(tmp_path / "c.db")
    load([
        {"date": "2026-12-16", "service": "Amazon Elastic Compute Cloud - Compute", "cost": 0.09, "unit": "USD", "estimated": 1},
        {"date": "2026-12-16", "service": "EC2 - Other", "cost": 0.01, "unit": "USD", "estimated": 0},
        {"date": "2026-12-16", "service": "Amazon ElastiCache", "cost": 0.40, "unit": "USD", "estimated": 0},
        {"date": "2026-12-10", "service": "EC2 - Other", "cost": 5.0, "unit": "USD", "estimated": 0},
    ], db)
    got = actual_cost(db, "2026-12-16", "2026-12-17")
    assert got["actual_usd"] == pytest.approx(0.10)
    assert got["estimated_rows"] == 1
