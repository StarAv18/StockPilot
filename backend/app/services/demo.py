import csv
import io
from datetime import date, timedelta
from functools import lru_cache
from random import Random

from app.schemas.workspace import Operations, SalesRow
from app.services.sales import fingerprint, parse_operations, parse_sales

SEED = 42
DEMO_START = date(2025, 1, 1)
DEMO_DAYS = 180


def synthetic_csvs(seed: int = SEED) -> tuple[bytes, bytes]:
    rng = Random(seed)
    sales, ops = io.StringIO(newline=""), io.StringIO(newline="")
    sales_writer = csv.DictWriter(sales, fieldnames=list(SalesRow.model_fields))
    ops_writer = csv.DictWriter(ops, fieldnames=list(Operations.model_fields))
    sales_writer.writeheader()
    ops_writer.writeheader()
    for index in range(20):
        sku = f"SKU-{index % 10 + 1:03}"
        location = f"LOC-{index // 10 + 1}"
        level = 2 + index % 10 * 3
        purchase = 3 + rng.randrange(1, 20)
        for day in range(DEMO_DAYS):
            when = DEMO_START + timedelta(days=day)
            weekly = (1.0, 0.9, 0.95, 1.05, 1.12, 1.25, 0.8)[when.weekday()]
            units = max(0, round(level * weekly + day * 0.025 + rng.gauss(0, 2)))
            if index % 5 == 0 and rng.random() < 0.65:
                units = 0
            if rng.random() < 0.03:
                units += rng.randrange(6, 18)
            sales_writer.writerow(dict(date=when, sku_id=sku, location_id=location,
                                       units_sold=units, selling_price=purchase * 2, currency="USD"))
        ops_writer.writerow(dict(
            sku_id=sku, location_id=location, on_hand=level * 5, inbound=0, backorders=0,
            lead_time_days=rng.randint(2, 7), review_period_days=7, unit_purchase_cost=purchase,
            holding_cost_per_unit_day=round(purchase * 0.001, 3), shortage_cost_per_unit=purchase * 2,
            fixed_order_cost=5, unit_volume=rng.randint(1, 4), target_cycle_service_level=0.95,
        ))
    return sales.getvalue().encode(), ops.getvalue().encode()


@lru_cache(maxsize=1)
def demo_data():
    sales_file, ops_file = synthetic_csvs()
    grouped, currency = parse_sales(sales_file)
    return grouped, currency, parse_operations(ops_file, grouped), fingerprint(sales_file, ops_file)
