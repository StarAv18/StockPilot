from datetime import date, timedelta
from statistics import mean, pstdev

DAY = timedelta(days=1)
LAGS = (1, 7, 14, 28)
HORIZONS = (7, 14, 28)
QUANTILES = (0.1, 0.5, 0.9)
FEATURES = [
    "series", "horizon", "weekday", "month", "day_of_month",
    "lag_1", "lag_7", "lag_14", "lag_28", "mean_7", "std_7", "mean_28", "std_28",
]


def trailing(history, origin, width):
    return [history.get(origin - offset * DAY) for offset in range(width)]


def feature_row(history, origin, horizon, series):
    target = origin + horizon * DAY
    window = trailing(history, origin, 28)
    if any(value is None for value in window):
        return None
    # Relative to the first unseen day, lag 1 is the last completed day.
    return [
        series, horizon, target.weekday(), target.month, target.day,
        *(window[lag - 1] for lag in LAGS),
        mean(window[:7]), pstdev(window[:7]), mean(window), pstdev(window),
    ]


def seasonal(history, origin, horizon):
    return history.get(origin - ((7 - horizon) % 7) * DAY)


def ordered(values):
    return sorted(max(0.0, float(value)) for value in values)


def supervised(histories, start: date, end: date):
    """Use identical target rows for every model and keep labels in this split."""
    for series, history in enumerate(histories):
        origin = max(min(history) + 27 * DAY, start - DAY)
        while origin < end:
            first = feature_row(history, origin, 1, series)
            if first is not None:
                moving_average = first[-4]
                for horizon in range(1, min(28, (end - origin).days) + 1):
                    target = origin + horizon * DAY
                    actual = history.get(target)
                    if actual is None:
                        continue
                    features = [
                        series, horizon, target.weekday(), target.month, target.day,
                        *first[5:],
                    ]
                    yield features, actual, seasonal(history, origin, horizon), moving_average
            origin += DAY
