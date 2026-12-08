"""Prepare a local M5 subset from competition files the operator obtained."""
import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from random import Random


def reader(file, required):
    rows = csv.DictReader(file)
    fields = rows.fieldnames or []
    if len(fields) != len(set(fields)) or not required <= set(fields):
        raise ValueError(f"Invalid header in {file.name}. Required columns: {sorted(required)}")
    return rows


def calendar_lookup(path):
    dates = {}
    with path.open(newline="", encoding="utf-8-sig") as file:
        for row in reader(file, {"d", "date", "wm_yr_wk"}):
            key = row["d"]
            if key in dates or not row["wm_yr_wk"]:
                raise ValueError(f"Duplicate or invalid calendar key {key}.")
            dates[key] = date.fromisoformat(row["date"]), row["wm_yr_wk"]
    return dates


def units(value):
    if not value or not value.isascii() or not value.isdecimal():
        raise ValueError("Sales quantities must be nonnegative integers.")
    return int(value)


def select_sales(path, count, seed, calendar):
    candidates = []
    seen = set()
    with path.open(newline="", encoding="utf-8-sig") as file:
        sales = reader(file, {"item_id", "store_id"})
        days = sorted((key for key in sales.fieldnames if re.fullmatch(r"d_\d+", key)), key=lambda key: int(key[2:]))
        if len(days) < 176 or days != [f"d_{i}" for i in range(1, len(days) + 1)]:
            raise ValueError("Expected at least 176 consecutive d_ columns beginning at d_1.")
        previous = None
        for key in days:
            if key not in calendar:
                raise ValueError(f"Calendar is missing {key}.")
            current = calendar[key][0]
            if previous and current != previous + timedelta(days=1):
                raise ValueError(f"Nonconsecutive date for {key}.")
            previous = current
        for row in sales:
            key = row["item_id"], row["store_id"]
            if not all(key) or key in seen:
                raise ValueError(f"Duplicate or invalid item/store key {key}.")
            seen.add(key)
            candidates.append((sum(units(row[day]) for day in days[:-56]), key))
    if len(candidates) < count:
        raise ValueError(f"Requested {count} series but only {len(candidates)} are available.")
    candidates.sort()
    rng = Random(seed)
    selected = set()
    for band in range(4):
        start, end = (len(candidates) * i // 4 for i in (band, band + 1))
        for _, key in rng.sample(candidates[start:end], count // 4 + (band < count % 4)):
            selected.add(key)
    return selected, days


def prices_lookup(path, selected, weeks):
    prices = {}
    with path.open(newline="", encoding="utf-8-sig") as file:
        for row in reader(file, {"item_id", "store_id", "wm_yr_wk", "sell_price"}):
            key = row["item_id"], row["store_id"]
            week = row["wm_yr_wk"]
            if key not in selected or week not in weeks:
                continue
            price_key = (*key, week)
            if price_key in prices:
                raise ValueError(f"Duplicate selected price key {price_key}.")
            price = Decimal(row["sell_price"])
            if not price.is_finite() or price < 0:
                raise ValueError(f"Invalid selling price for {price_key}.")
            prices[price_key] = str(price)
    return prices


def prepare(sales_file, calendar_file, prices_file, output_dir, count=20, seed=42):
    if not 20 <= count <= 50:
        raise ValueError("Select between 20 and 50 series.")
    calendar = calendar_lookup(calendar_file)
    selected, days = select_sales(sales_file, count, seed, calendar)
    prices = prices_lookup(prices_file, selected, {calendar[key][1] for key in days})
    coverage = Counter()
    output = []
    with sales_file.open(newline="", encoding="utf-8-sig") as file:
        for row in reader(file, {"item_id", "store_id"}):
            key = row["item_id"], row["store_id"]
            if key not in selected:
                continue
            for day in days:
                timestamp, week = calendar[day]
                price = prices.get((*key, week))
                coverage["price_present" if price is not None else "price_missing"] += 1
                output.append((timestamp.isoformat(), *key, units(row[day]), price or "", "USD"))
    if len(output) != len(days) * len(selected):
        raise ValueError("Unsafe join cardinality.")
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "m5_sales.csv"
    with target.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["date", "sku_id", "location_id", "units_sold", "selling_price", "currency"])
        writer.writerows(sorted(output))
    audit = {
        "source": sales_file.name, "seed": seed, "series": sorted(selected), "rows": len(output),
        "coverage": dict(coverage), "selection_excludes_final_days": 56,
        "source_sha256": {file.name: digest(file) for file in (sales_file, calendar_file, prices_file)},
        "output_sha256": digest(target),
    }
    (output_dir / "m5_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    return audit


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--sales", type=Path, required=True)
    args.add_argument("--calendar", type=Path, required=True)
    args.add_argument("--prices", type=Path, required=True)
    args.add_argument("--output", type=Path, default=Path("data/processed/m5"))
    args.add_argument("--series", type=int, default=20)
    args.add_argument("--seed", type=int, default=42)
    values = args.parse_args()
    evidence = prepare(values.sales, values.calendar, values.prices, values.output, values.series, values.seed)
    print(f"Wrote {evidence['rows']:,} rows for {len(evidence['series'])} series.")
