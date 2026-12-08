"""Offline training. Run from backend with python -m app.forecasting.training."""
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import lightgbm as lgb
import numpy as np

from app.forecasting.features import DAY, FEATURES, QUANTILES, supervised
from app.services.demo import demo_data
from app.services.sales import parse_sales

VERSION = "direct-quantile-v1"
CONFIG = {
    "objective": "quantile", "num_threads": 2, "deterministic": True,
    "force_col_wise": True, "verbosity": -1, "seed": 42,
    "learning_rate": 0.1, "num_leaves": 15, "min_data_in_leaf": 40,
}
ROUNDS = 45


def matrices(histories, start, end):
    records = list(supervised(histories, start, end))
    if not records:
        raise ValueError(f"No eligible rows in {start} through {end}")
    features, actual, naive, average = zip(*records)
    return tuple(np.asarray(values) for values in (features, actual, naive, average))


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


def evaluate(models, batch):
    features, actual, naive, average = batch
    raw = np.column_stack([model.predict(features, num_threads=2) for model in models])
    predicted = np.sort(np.maximum(0, raw), axis=1)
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


def train(rows, source, input_hash, output):
    keys = sorted(rows)
    histories = [{row.date: row.units_sold for row in rows[key]} for key in keys]
    start = min(map(min, histories))
    end = max(map(max, histories))
    train_end = end - 56 * DAY
    validation_end = end - 28 * DAY
    x, y, _, _ = matrices(histories, start, train_end)
    training = lgb.Dataset(x, label=y, feature_name=FEATURES, categorical_feature=["series"])
    models = [lgb.train({**CONFIG, "alpha": q}, training, num_boost_round=ROUNDS) for q in QUANTILES]
    validation = evaluate(models, matrices(histories, train_end + DAY, validation_end))
    holdout = evaluate(models, matrices(histories, validation_end + DAY, end))
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    card = {
        "version": VERSION, "source": source, "input_sha256": input_hash, "base_commit": commit,
        "train_end": str(train_end), "validation_end": str(validation_end), "test_end": str(end),
        "training_rows": len(y), "series_count": len(keys), "config": CONFIG, "rounds": ROUNDS,
        "selection": "Fixed configuration. Validation diagnostics only. Holdout scored after configuration was fixed.",
        "limitations": "Observed sales can be censored by stockouts. Daily intervals are marginal. "
                       "Overlapping origins are dependent. Coverage is an empirical frequency.",
    }
    bundle = {
        "card": card, "series": keys, "metrics": {"validation": validation, "test": holdout},
        "models": [model.model_to_string() for model in models],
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
    args = parser.parse_args()
    if args.sales:
        data = args.sales.read_bytes()
        rows, _ = parse_sales(data)
        source, digest = "M5 observed sales", hashlib.sha256(data).hexdigest()
    else:
        rows, _, _, digest = demo_data()
        source = "Synthetic demo"
    card, metrics = train(rows, source, digest, args.output)
    print(json.dumps({"model_card": card, "held_out": metrics}, indent=2))


if __name__ == "__main__":
    main()
