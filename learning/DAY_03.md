# Day 3 · Forecasting daily sales and measuring uncertainty

A retailer needs a forecast of the typical sales day and a sense of how far sales could vary. The Forecasts page shows the median (P50) and an interval between P10 and P90. These are conditional daily percentiles in units sold. Sales can understate demand when a shelf is empty.

## From history to three tree ensembles

A decision tree splits a feature into subgroups and assigns a prediction to each leaf. Gradient boosting builds a sequence of small trees, adding each new tree to improve the ensemble's training loss. StockPilot fits one LightGBM ensemble each for the 10th, 50th and 90th percentiles. Given error (e=y-f), the quantile or pinball loss is (max(qe,(q-1)e)). At P90, underpredicting by 2 costs 1.8 and overpredicting by 2 costs 0.2. That asymmetry pushes the estimate toward the upper tail.

[`features.py`](../backend/app/forecasting/features.py) generates calendar features for the target day and stores lag 1, 7, 14 and 28 and trailing mean and population standard deviation over 7 and 28 days. Lag 1 is the last completed origin day. For an origin of May 1 and a 7-day lead, the label is May 8 and the latest sales input is May 1. The pooled model also receives the SKU/store series category and day lead. Every future lead is predicted directly from the same observed history. The feature builder skips windows with missing dates and ignores prices. Predictions are clipped at zero and sorted across quantiles before scoring and presentation.

## Chronological evaluation

The last 28 target dates are held out, the previous 28 are validation, and the earlier dates are training. Rolling origins produce leads up to 28, with targets kept in the respective block. The fixed configuration uses 45 rounds, a learning rate of 0.1, at most 15 leaves per tree and seed 42. Validation provides diagnostics. Holdout predictions and baseline errors use identical pairs of origins and targets. They can use sales already observed at their rolling origin. The model fit uses no validation or test labels.

| Dataset | Train end | Validation end | Test end | Held-out rows | LightGBM P50 MAE | Seasonal MAE | Moving average MAE | P10–P90 coverage |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Seeded synthetic demo | 2025-05-04 | 2025-06-01 | 2025-06-29 | 8,120 | 3.051 | 3.667 | 3.828 | 72.9% |
| Local M5 sample | 2016-03-27 | 2016-04-24 | 2016-05-22 | 8,120 | 0.670 | 0.952 | 0.808 | 90.3% |

MAE is the average absolute P50 error in units. Coverage is the fraction of observed sales inside the inclusive interval. Calibration counts the fraction at or below each quantile. Discrete unit sales create ties, and repeated targets across leads make the scored rows dependent. The nominal coverage is 80%. The demo intervals covered less and the M5 intervals covered more. The local M5 result describes the sampled 20 series. It cannot establish performance for all M5 products or retail inventory systems.

## Request and fallback

```mermaid
flowchart LR
  A[Forecasts page] --> B[Workspace forecast API]
  B --> C[Session ownership and series selection]
  C --> D[Matching offline model or seasonal fallback]
  D --> E[Quantiles, provenance and chart]
```

The [training module](../backend/app/forecasting/training.py) writes a local JSON bundle with three model texts, the configuration and split, source hash, commit lineage, and evaluation by lead. The [API](../backend/app/api/workspaces.py) checks workspace ownership and input provenance before handing the series to the [serving code](../backend/app/forecasting/service.py). The [Forecasts page](../frontend/src/pages/Forecasts.tsx) pairs the results with historical observations and shows version, cutoff and evaluation when available.

Other workspace inputs repeat the last seven calendar days. At least 14 observed week-over-week pairs are needed to estimate empirical residual quantiles. For example, with a seasonal forecast of 10 and residual endpoints of −3 and +4, the forecast displays 7, 10 and 14. This is a conditional heuristic without a measured coverage guarantee for the upload. Missing recent days or insufficient pairs return an actionable error.

A moving average is a useful point baseline but it ignores weekly seasonality. A model per series gives each product its own fit but loses information shared across similar series. Direct horizons avoid feeding predicted sales back as features, at the cost of a larger training matrix. For later inventory work, resampling contiguous out-of-sample residual blocks can preserve short-run dependence across daily errors. Summing daily percentiles would ignore that dependence. Demand path construction is the Day 4 milestone.

See the [README](../README.md) for reproduction commands and [forecast tests](../backend/tests/test_forecast.py) for the leakage sentinel, chronological and quantile invariants, artifact round trip and session scoping.

## Model revision · Weekday history and interval adjustment

The v2 candidate adds five inputs to the direct-horizon model. For the target weekday it summarizes the four matching dates in the 28-day history by mean, most recent value, and standard deviation. It also counts recent zero-sales days and measures time since the last nonzero day, capped at 28. All five inputs stop at the forecast origin. These statistics let the model distinguish recurring weekday patterns from intermittent sales.

For each dataset, the candidate used the same chronological splits and baseline rows as v1. The trainer compared 25, 45, 70, and 100 rounds using validation P50 MAE, then selected 100 rounds for both datasets. On the demo, intermediate validation MAE fell from 3.117 at 25 rounds to 2.792 at 100. Exploratory blends with seasonal naive or the trailing average had higher validation MAE and were dropped.

The trainer adjusts the interval after ordering the quantiles. For observed sales `y`, lower prediction `L`, and upper prediction `U`, it computes `s = max(L - y, y - U)` for each validation target. The empirical 80th percentile of these scores determines a single signed adjustment applied to both endpoints, with clipping at zero and the median. For the synthetic demo the adjustment is approximately 0.915 units per endpoint. A preliminary interval of [2, 6] therefore becomes approximately [1.085, 6.915]. The median is preserved. On M5, the adjustment was zero. The validation windows overlap and outcomes are discrete, so this adjustment provides no distribution-free coverage guarantee.

| Dataset and version | Test P50 MAE | Mean P10/P50/P90 pinball loss | Test coverage | Decision |
| --- | ---: | ---: | ---: | --- |
| Synthetic demo v1 | 3.051 | 1.007 | 72.9% | Reference |
| Synthetic demo v2 | 2.909 | 0.937 | 80.8% | Adopt |
| M5 v1 | 0.670 | 0.215 | 90.3% | Retain |
| M5 v2 candidate | 0.694 | 0.219 | 91.1% | Reject |

Demo aggregate MAE decreased 4.7% and mean pinball loss decreased 7.0%. Coverage moved closer to the nominal 80%. At lead 7, MAE moved from 3.089 to 2.867 on 440 predictions. At lead 14, it moved from 2.990 to 2.880 on 300. At lead 28, it rose from 2.764 to 2.873 on 20 predictions. M5 validation MAE improved slightly, from 0.711 to 0.709, but the candidate regressed on the historical holdout. These results reuse the previously reported holdout. The comparison is retrospective and supports the current release decision. Generalization to another period needs a fresh evaluation.

The artifact records the selected rounds, validation scores, adjustment, input hash and version. Training and serving share feature construction and interval adjustment. Use `--model-version direct-quantile-v1` or `--model-version direct-quantile-v2` to reproduce either version on the same data. The [README](../README.md) documents the recommended defaults.
