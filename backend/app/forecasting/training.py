"""Offline training. Run from backend with python -m app.forecasting.training."""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

import lightgbm as lgb
import numpy as np

from app.forecasting.features import (
    BASE_FEATURES, DAY, FEATURES, LEGACY_VERSION, QUANTILES, V2_VERSION, VERSION, adjust_interval, supervised,
)
from app.services.demo import demo_data, synthetic_csvs
from app.services.sales import parse_sales

CONFIG = {
    "objective": "quantile", "num_threads": 2, "deterministic": True,
    "force_col_wise": True, "verbosity": -1, "seed": 42,
    "learning_rate": 0.1, "num_leaves": 15, "min_data_in_leaf": 40,
}
LEGACY_ROUNDS = 45
ROUND_CANDIDATES = (25, 45, 70, 100)
AUGMENTATION_SEEDS = (101, 103, 107, 109, 113, 127, 131)


def matrices(histories, start, end, version=VERSION):
    records = list(supervised(histories, start, end, version))
    if not records:
        raise ValueError(f"No eligible rows in {start} through {end}")
    features, actual, naive, average = zip(*records)
    dtype = np.float64 if version == LEGACY_VERSION else np.float32
    return np.asarray(features, dtype=dtype), np.asarray(actual), np.asarray(naive), np.asarray(average)


def scores(actual, predictions, naive, average):
    error = actual[:, None] - predictions
    quantiles = np.asarray(QUANTILES)
    pinball = np.maximum(quantiles * error, (quantiles - 1) * error)
    return {
        "n": len(actual),
        "mae": float(np.mean(np.abs(error[:, 1]))),
        "seasonal_mae": float(np.mean(np.abs(actual - naive))),
        "moving_average_mae": float(np.mean(np.abs(actual - average))),
        "pinball": pinball.mean(axis=0).tolist(),
        "coverage": float(np.mean((error[:, 0] >= 0) & (error[:, 2] <= 0))),
        "calibration": (error <= 0).mean(axis=0).tolist(),
    }


def predict(models, features, rounds):
    return np.column_stack([
        model.predict(features, num_iteration=rounds, num_threads=2) for model in models
    ])


def ordered_predictions(raw):
    return np.sort(np.maximum(0, raw), axis=1)


def fit_validation(models, batch):
    features, actual, _, _ = batch
    ranked = []
    for rounds in ROUND_CANDIDATES:
        raw = predict(models, features, rounds)
        median = ordered_predictions(raw)[:, 1]
        ranked.append((float(np.mean(np.abs(actual - median))), rounds))
    _, rounds = min(ranked)
    adjustment = interval_adjustment(models, features, actual, rounds)
    return rounds, adjustment, {str(count): mae for mae, count in ranked}


def interval_adjustment(models, features, actual, rounds):
    intervals = ordered_predictions(predict(models, features, rounds))
    errors = np.maximum(intervals[:, 0] - actual, actual - intervals[:, 2])
    return float(np.quantile(errors, 0.8, method="higher"))


def to_histories(rows, keys):
    return [{row.date: row.units_sold for row in rows[key]} for key in keys]


def evaluate(models, batch, rounds, adjustment):
    features, actual, naive, average = batch
    raw = predict(models, features, rounds)
    predicted = np.asarray([adjust_interval(row, adjustment) for row in ordered_predictions(raw)])
    by_horizon = {}
    for horizon in range(1, 29):
        mask = features[:, 1] == horizon
        if mask.any():
            by_horizon[str(horizon)] = scores(actual[mask], predicted[mask], naive[mask], average[mask])
    return {
        "aggregate": scores(actual, predicted, naive, average),
        "by_horizon": by_horizon,
        "crossed_before_sorting": int(np.any(np.diff(raw, axis=1) < 0, axis=1).sum()),
    }


def train(rows, source, input_hash, output, version=VERSION, augmentation_seeds=()):
    keys = sorted(rows)
    histories = to_histories(rows, keys)
    additional_histories = [
        to_histories(parse_sales(synthetic_csvs(seed)[0])[0], keys) for seed in augmentation_seeds
    ]
    start = min(map(min, histories))
    end = max(map(max, histories))
    train_end = end - 56 * DAY
    validation_end = end - 28 * DAY
    legacy = version == LEGACY_VERSION
    x, y, _, _ = matrices(histories, start, train_end, version)
    if additional_histories:
        batches = [matrices(history, start, train_end, version) for history in additional_histories]
        x = np.concatenate([x, *(batch[0] for batch in batches)])
        y = np.concatenate([y, *(batch[1] for batch in batches)])
    feature_names = BASE_FEATURES if legacy else FEATURES
    training = lgb.Dataset(x, label=y, feature_name=feature_names, categorical_feature=["series"])
    max_rounds = LEGACY_ROUNDS if legacy else max(ROUND_CANDIDATES)
    models = [lgb.train({**CONFIG, "alpha": q}, training, num_boost_round=max_rounds) for q in QUANTILES]
    validation_batch = matrices(histories, train_end + DAY, validation_end, version)
    if legacy:
        rounds, adjustment, candidates = LEGACY_ROUNDS, 0.0, {}
    else:
        rounds, adjustment, candidates = fit_validation(models, validation_batch)
    if additional_histories:
        batches = [validation_batch, *(matrices(history, train_end + DAY, validation_end, version)
                                       for history in additional_histories)]
        # Use the most conservative validation adjustment across training seeds.
        adjustment = max(interval_adjustment(models, batch[0], batch[1], rounds) for batch in batches)
    validation = evaluate(models, validation_batch, rounds, adjustment)
    holdout = evaluate(models, matrices(histories, validation_end + DAY, end, version), rounds, adjustment)
    commit = os.getenv("STOCKPILOT_BUILD_REVISION")
    if not commit:
        try:
            commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        except (FileNotFoundError, subprocess.CalledProcessError):
            commit = None
    code = hashlib.sha256(Path(__file__).read_bytes() + Path(__file__).with_name("features.py").read_bytes()).hexdigest()
    card = {
        "version": version, "source": source, "input_sha256": input_hash, "base_commit": commit,
        "training_code_sha256": code,
        "train_end": str(train_end), "validation_end": str(validation_end), "test_end": str(end),
        "training_rows": len(y), "series_count": len(keys), "config": CONFIG, "rounds": rounds,
        "augmentation_seeds": list(augmentation_seeds),
        "calibration_selection": "maximum across seed validation windows" if additional_histories else "single validation window",
        "selection": "Fixed 45 rounds." if legacy else "Rounds selected by validation median MAE.",
        "validation_mae_by_round": candidates,
        "interval_adjustment": adjustment,
        "interval_calibration": "none" if legacy else "validation residual adjustment",
        "limitations": "Observed sales can be censored by stockouts. Daily intervals are marginal. "
                       "Overlapping origins are dependent. Coverage is an empirical frequency.",
    }
    bundle = {
        "card": card, "series": keys, "metrics": {"validation": validation, "test": holdout},
        "models": [model.model_to_string(num_iteration=rounds) for model in models],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=output.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(bundle, handle, allow_nan=False)
            handle.flush()
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
    return card, holdout["aggregate"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sales", type=Path, help="Canonical sales CSV. Omit for the seeded synthetic demo.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-version", choices=(LEGACY_VERSION, V2_VERSION, VERSION),
                        help="Override the default model version for the selected data source.")
    args = parser.parse_args()
    if args.sales:
        data = args.sales.read_bytes()
        rows, _ = parse_sales(data)
        source, digest = "M5 observed sales", hashlib.sha256(data).hexdigest()
    else:
        rows, _, _, digest = demo_data()
        source = "Synthetic demo"
    version = args.model_version or (LEGACY_VERSION if args.sales else VERSION)
    if args.sales and version == VERSION:
        parser.error("v3 is calibrated for the synthetic demo. Use v1 or v2 for observed sales.")
    seeds = AUGMENTATION_SEEDS if version == VERSION else ()
    card, metrics = train(rows, source, digest, args.output, version, augmentation_seeds=seeds)
    print(json.dumps({"model_card": card, "held_out": metrics}, indent=2))


if __name__ == "__main__":
    main()
