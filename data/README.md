# StockPilot data dictionary

## Sales CSV

| Field | Meaning |
| --- | --- |
| date | ISO daily observation date |
| sku_id | Product identifier, up to 80 characters |
| location_id | Store or warehouse identifier, up to 80 characters. Defaults to LOC-1 |
| units_sold | Whole units recorded as sold, between 0 and 1,000,000 |
| selling_price | Optional nonnegative selling price per unit |
| currency | Optional three-letter uppercase currency code. Supply one currency per workspace |

The primary key is date, SKU and location. An omitted day between the first and last observation of a series is unknown. A recorded 0 is zero sales. A stockout can censor sales even on a day with a record. Uploads are limited to 50 series, 100,000 rows and 5 MiB per file. Validation returns up to 20 row issues and rejects the file as a unit.

## Operations CSV

| Field | Meaning |
| --- | --- |
| sku_id, location_id | Existing sales series key, one row per series |
| on_hand, inbound | Nonnegative whole units. Inbound defaults to 0 |
| inbound_arrival_date | ISO date after the latest sales observation, required for outstanding inbound |
| backorders | 0 under the lost-sales convention |
| lead_time_days, review_period_days | Positive whole days |
| unit_purchase_cost | Positive procurement cost per unit |
| holding_cost_per_unit_day | Nonnegative cost per unit per day |
| shortage_cost_per_unit | Nonnegative cost per lost unit |
| fixed_order_cost | Nonnegative cost per order |
| unit_volume | Positive volume per unit |
| target_cycle_service_level | Probability strictly between 0 and 1 |

Templates are available in the Data page. The synthetic demo generates 20 SKU/location series across 180 days with seed 42. Weekly factors, trend, random variation, intermittent zeros and spikes produce varied histories. Simulated operating inputs use lead times of 2–7 days and volume of 1–4 units per product unit. Currency is explicitly USD.

## M5 acquisition and audit

The workspace contains no M5 data or Kaggle credentials. The unauthenticated download endpoint returned 401. Accept the competition terms in Kaggle and obtain access in your own account before acquiring its files. Check terms before distributing either raw data or derived output. The deployed demo uses synthetic data. [Kaggle competition](https://www.kaggle.com/competitions/m5-forecasting-uncertainty/data) · [Competition rules](https://www.kaggle.com/competitions/m5-forecasting-uncertainty/rules)

Keep the raw files in the ignored data/raw directory. Select either sales_train_evaluation.csv or sales_train_validation.csv so overlapping days cannot be ingested twice.

```sh
python scripts/prepare_m5.py \
  --sales data/raw/sales_train_evaluation.csv \
  --calendar data/raw/calendar.csv \
  --prices data/raw/sell_prices.csv \
  --output data/processed/m5 --series 20 --seed 42
```

The script samples from four training-volume strata after dropping the last 56 days from selection. It preserves item/store keys, joins the calendar by day code and prices by item/store/week, verifies cardinality, and audits missing prices and SHA-256 hashes. It writes local canonical sales and an audit JSON. Missing prices remain blank. M5 prices are selling prices. M5 does not supply procurement costs, on-hand quantities or lead times.
