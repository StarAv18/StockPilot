from math import ceil
from random import Random
from statistics import mean

from app.forecasting.features import DAY, seasonal

MAX_HORIZON = 28
BLOCK = 7
RESIDUAL_LOOKBACK = 180


def empirical_quantile(values, probability):
    return sorted(values)[max(0, ceil(len(values) * probability) - 1)]


def seasonal_points(history, origin, days):
    points = [seasonal(history, origin, lead) for lead in range(1, days + 1)]
    if None in points:
        observed = [history[origin - age * DAY] for age in range(28) if origin - age * DAY in history]
        average = mean(observed) if observed else 0
        points = [average if value is None else value for value in points]
    return points


def demand_paths(history, origin, points, count, rng: Random):
    residuals = {
        day: history[day] - history[day - 7 * DAY]
        for day in (origin - offset * DAY for offset in range(RESIDUAL_LOOKBACK))
        if day in history and day - 7 * DAY in history
    }
    blocks = [
        tuple(residuals[day + step * DAY] for step in range(BLOCK))
        for day in sorted(residuals)
        if all(day + step * DAY in residuals for step in range(BLOCK))
    ]
    if not blocks:
        blocks = [(residuals[day],) for day in sorted(residuals)] or [(0,)]
    result = []
    for _ in range(count):
        noise = []
        while len(noise) < len(points):
            noise.extend(rng.choice(blocks))
        result.append(tuple(max(0, round(point + error)) for point, error in zip(points, noise)))
    method = "7-day seasonal residual blocks" if len(blocks[0]) == BLOCK else (
        "Individual seasonal residuals" if residuals else "Point forecast with zero residuals"
    )
    return result, method
