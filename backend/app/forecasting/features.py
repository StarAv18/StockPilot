from datetime import date, timedelta
from statistics import mean, pstdev

DAY = timedelta(days=1)
LAGS = (1, 7, 14, 28)
HORIZONS = (7, 14, 28)
QUANTILES = (0.1, 0.5, 0.9)
LEGACY_VERSION = "direct-quantile-v1"
V2_VERSION = "direct-quantile-v2"
VERSION = "direct-quantile-v3"
BASE_FEATURES = [
    "series", "horizon", "weekday", "month", "day_of_month",
    "lag_1", "lag_7", "lag_14", "lag_28", "mean_7", "std_7", "mean_28", "std_28",
]
FEATURES = BASE_FEATURES + [
    "weekday_mean", "weekday_recent", "weekday_std", "zero_days_28", "days_since_sale",
]


def origin_features(history, origin, version):
    window = [history.get(origin - offset * DAY) for offset in range(28)]
    if any(value is None for value in window):
        return None
    # Relative to the first unseen day, lag 1 is the last completed day.
    base = [
        *(window[lag - 1] for lag in LAGS),
        mean(window[:7]), pstdev(window[:7]), mean(window), pstdev(window),
    ]
    if version == LEGACY_VERSION:
        return base, ()
    zero_days = window.count(0)
    age = next((offset for offset, units in enumerate(window) if units > 0), 28)
    weekdays = []
    for offset in range(7):
        same_weekday = window[offset::7]
        weekdays.append((mean(same_weekday), same_weekday[0], pstdev(same_weekday), zero_days, age))
    return base, weekdays


def target_features(prepared, origin, horizon, series):
    base, weekdays = prepared
    target = origin + horizon * DAY
    seasonal_features = weekdays[(7 - horizon) % 7] if weekdays else ()
    return [series, horizon, target.weekday(), target.month, target.day, *base, *seasonal_features]


def feature_row(history, origin, horizon, series, version=VERSION):
    prepared = origin_features(history, origin, version)
    if prepared is None:
        return None
    return target_features(prepared, origin, horizon, series)


def seasonal(history, origin, horizon):
    return history.get(origin - ((7 - horizon) % 7) * DAY)


def ordered(values):
    return sorted(max(0.0, float(value)) for value in values)


def adjust_interval(values, adjustment):
    low, median, high = values
    return min(median, max(0.0, low - adjustment)), median, max(median, high + adjustment)


def supervised(histories, start: date, end: date, version=VERSION):
    """Use identical target rows for every model and keep labels in this split."""
    for series, history in enumerate(histories):
        origin = max(min(history) + 27 * DAY, start - DAY)
        while origin < end:
            prepared = origin_features(history, origin, version)
            if prepared is not None:
                base, _ = prepared
                moving_average = base[4]
                for horizon in range(1, min(28, (end - origin).days) + 1):
                    actual = history.get(origin + horizon * DAY)
                    if actual is not None:
                        yield (target_features(prepared, origin, horizon, series), actual,
                               seasonal(history, origin, horizon), moving_average)
            origin += DAY
