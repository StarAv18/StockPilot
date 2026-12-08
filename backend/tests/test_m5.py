import csv
import importlib.util
from datetime import date, timedelta
from pathlib import Path

import pytest

MODULE = Path(__file__).resolve().parents[2] / "scripts" / "prepare_m5.py"
spec = importlib.util.spec_from_file_location("prepare_m5", MODULE)
m5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m5)


def fixture(tmp_path, duplicate_price=False):
    sales, dates, prices = (tmp_path / name for name in ("sales.csv", "calendar.csv", "prices.csv"))
    with sales.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["item_id", "store_id", *(f"d_{i}" for i in range(1, 177))])
        for item in range(24):
            writer.writerow([f"SKU-{item}", "STORE", *([item] * 176)])
    with dates.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["d", "date", "wm_yr_wk"])
        for day in range(176):
            writer.writerow([f"d_{day + 1}", date(2025, 1, 1) + timedelta(days=day), day // 7])
    with prices.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["item_id", "store_id", "wm_yr_wk", "sell_price"])
        for item in range(24):
            row = [f"SKU-{item}", "STORE", 0, "9.50"]
            writer.writerow(row)
            if duplicate_price:
                writer.writerow(row)
    return sales, dates, prices


def test_m5_join_preserves_cardinality_and_missing_prices(tmp_path):
    paths = fixture(tmp_path)
    result = m5.prepare(*paths, tmp_path / "out")
    duplicate = m5.prepare(*paths, tmp_path / "repeat")
    assert result == duplicate
    assert result["rows"] == 3520
    assert result["coverage"] == {"price_present": 140, "price_missing": 3380}
    with (tmp_path / "out" / "m5_sales.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len({(row["date"], row["sku_id"], row["location_id"]) for row in rows}) == 3520
    assert rows[0]["selling_price"] == "9.50"
    assert rows[-1]["selling_price"] == ""


def test_m5_rejects_duplicate_selected_price_keys(tmp_path):
    with pytest.raises(ValueError, match="Duplicate selected price"):
        m5.prepare(*fixture(tmp_path, duplicate_price=True), tmp_path / "out")
