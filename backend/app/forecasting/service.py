import json
import logging
from math import isfinite
from pathlib import Path
from statistics import quantiles

from app.forecasting.features import (
    BASE_FEATURES, DAY, FEATURES, LEGACY_VERSION, V2_VERSION, VERSION, adjust_interval,
    ordered, origin_features, seasonal, target_features,
)


class ForecastArtifact:
    def __init__(self, bundle):
        import lightgbm as lgb

        self.card = bundle["card"]
        self.version = self.card["version"]
        self.interval_adjustment = float(self.card.get("interval_adjustment", 0.0))
        if self.version not in (LEGACY_VERSION, V2_VERSION, VERSION) or not isfinite(self.interval_adjustment):
            raise ValueError("Unsupported forecast version or interval adjustment")
        self.numpy_dtype = "float64" if self.version == LEGACY_VERSION else "float32"
        self.metrics = bundle["metrics"]["test"]
        self.series = {tuple(key): index for index, key in enumerate(bundle["series"])}
        try:
            self.models = [lgb.Booster(model_str=model) for model in bundle["models"]]
        except lgb.basic.LightGBMError as error:
            raise ValueError("Invalid forecast model") from error
        names = BASE_FEATURES if self.version == LEGACY_VERSION else FEATURES
        if len(self.models) != 3 or any(model.feature_name() != names for model in self.models):
            raise ValueError("Forecast model features do not match the version")

    @classmethod
    def load(cls, path: str | None):
        if not path:
            return None
        try:
            return cls(json.loads(Path(path).read_text(encoding="utf-8")))
        except (ImportError, ValueError, TypeError, KeyError, OSError):
            logging.getLogger(__name__).warning("Forecast artifact could not be loaded.")
            return None


def forecast_series(rows, key, horizon, artifact=None):
    history = {row.date: row.units_sold for row in rows}
    origin = max(history)
    index = artifact.series.get(key) if artifact else None
    prepared = origin_features(history, origin, artifact.version) if index is not None else None
    if prepared is not None:
        import numpy as np

        features = np.asarray(
            [target_features(prepared, origin, step, index) for step in range(1, horizon + 1)],
            dtype=artifact.numpy_dtype,
        )
        columns = [model.predict(features, num_threads=1) for model in artifact.models]
        values = [adjust_interval(ordered(row), artifact.interval_adjustment) for row in zip(*columns)]
        method, version = "LightGBM quantiles", artifact.version
    else:
        residuals = []
        for day, value in history.items():
            earlier = history.get(day - 7 * DAY)
            if earlier is not None:
                residuals.append(value - earlier)
        points = [seasonal(history, origin, step) for step in range(1, horizon + 1)]
        if len(residuals) < 14 or None in points:
            raise ValueError("Forecasts need the latest seven days and at least 14 observed week-over-week pairs.")
        low, *_, high = quantiles(residuals, n=10, method="inclusive")
        values = [ordered([point + min(0, low), point, point + max(0, high)]) for point in points]
        method, version = "Seasonal naive with empirical residuals", "seasonal-residual-v1"
    return {
        "sku_id": key[0], "location_id": key[1], "as_of": origin, "method": method, "version": version,
        "points": [
            {"date": origin + step * DAY, "p10": low, "p50": middle, "p90": high}
            for step, (low, middle, high) in enumerate(values, 1)
        ],
    }
