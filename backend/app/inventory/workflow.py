from random import Random
from statistics import mean

from app.forecasting.features import DAY
from app.forecasting.service import forecast_series
from app.inventory.allocation import candidate, optimize, spend_for
from app.inventory.demand import MAX_HORIZON, demand_paths, seasonal_points
from app.inventory.simulation import replay, summarize


def prepare(item, config, historical_days=0):
    origin = item.summary.end_date - historical_days * DAY
    if not item.operations:
        raise ValueError("Upload operating inputs with sales, or load the synthetic demo.")
    series = {}
    actual = {}
    for key, ops in sorted(item.operations.items()):
        lead = config.lead_time_override or ops.lead_time_days
        if lead + ops.review_period_days > MAX_HORIZON:
            raise ValueError("Lead time plus review period must be 28 days or fewer.")
        complete = {row.date: row.units_sold for row in item.rows[key]}
        history = {day: value for day, value in complete.items() if day <= origin}
        if not history or (origin - max(history)).days >= 7:
            raise ValueError("Every planned series needs observed sales within the last seven days of the planning origin.")
        series[key] = history, ops, lead
        if historical_days:
            targets = [complete.get(origin + (offset + 1) * DAY) for offset in range(historical_days)]
            if None in targets:
                raise ValueError("Historical replay requires complete held-out daily sales for every planned series.")
            actual[key] = targets
    return origin, series, actual


def forecast_points(item, artifact, key, history, origin, days):
    if max(history) == origin and artifact is not None:
        try:
            result = forecast_series(item.rows[key], key, days, artifact)
            return [row["p50"] for row in result["points"]], result["method"]
        except ValueError:
            pass
    return seasonal_points(history, origin, days), "Seasonal point forecast"


def plan(item, config, artifact):
    origin, series, _ = prepare(item, config)
    rng = Random(config.seed)
    candidates = []
    assumptions = set()
    for key, (history, ops, lead) in series.items():
        protection = lead + ops.review_period_days
        points, forecast_method = forecast_points(item, artifact, key, history, origin, protection)
        paths, residual_method = demand_paths(history, origin, points, 20, rng)
        assumptions.add(f"{forecast_method}: {residual_method}.")
        arrived = ops.inbound if ops.inbound and ops.inbound_arrival_date <= origin + protection * DAY else 0
        candidates.append(candidate(key, ops, list(map(sum, paths)), lead, ops.on_hand, ops.inbound, arrived,
                                    config.service_level or ops.target_cycle_service_level))
    quantities, status, bounds, warning = optimize(candidates, config.budget, config.capacity)
    outlay, volume = spend_for(candidates, quantities)
    warnings = sorted(assumptions)
    warnings.append("Service is a projection over sampled protection demand. Receiving capacity applies to this order batch.")
    if len(series) != len(item.rows):
        warnings.append("Series without operating inputs were excluded.")
    if warning:
        warnings.append(warning)
    recommendations = []
    for row, quantity in zip(candidates, quantities):
        expected = mean(row.demand)
        projected = sum(value <= row.available + quantity for value in row.demand) / len(row.demand)
        cost, cube = spend_for([row], [quantity])
        recommendations.append({
            "sku_id": row.key[0], "location_id": row.key[1], "lead_time": row.lead,
            "protection_days": row.protection, "inventory_position": row.position,
            "on_hand": row.ops.on_hand, "inbound": row.ops.inbound,
            "expected_demand": expected, "safety_stock": max(0, row.target - expected),
            "order_up_to": row.target, "desired": row.desired, "order": quantity,
            "service_target": row.service, "projected_service": projected,
            "purchase_outlay": cost / 10_000, "receiving_volume": cube / 10_000,
            "unit_purchase_cost": row.ops.unit_purchase_cost,
        })
    if any(row["projected_service"] < row["service_target"] for row in recommendations):
        warnings.append("Some projected service levels are below target under the current inputs and constraints.")
    return {
        "as_of": origin.isoformat(), "solver_status": status, **(bounds or {}),
        "purchase_outlay": outlay / 10_000, "receiving_volume": volume / 10_000,
        "warnings": warnings, "recommendations": recommendations,
    }


def simulate(item, config, artifact, policies):
    historical = config.mode == "historical"
    if historical and (config.days != 28 or config.demand_multiplier != 1):
        raise ValueError("Historical replay uses the final 28 observed days with a demand multiplier of 1.")
    origin, series, observed = prepare(item, config, config.days if historical else 0)
    if config.shortage_cost_multiplier != 1:
        series = {key: (history, ops.model_copy(update={
            "shortage_cost_per_unit": ops.shortage_cost_per_unit * config.shortage_cost_multiplier
        }), lead) for key, (history, ops, lead) in series.items()}
    count = 1 if historical else config.paths
    if count * config.days * len(series) > 28_000:
        raise ValueError("Reduce the paths or days to at most 28,000 series-days per policy.")
    rng = Random(config.seed)
    warnings = [
        "Both policies use the same budget and receiving-volume limits per review and the same feasible ranking allocator.",
        "Operating cost includes holding, ordering and lost-sales penalties. Purchase outlay is reported separately.",
    ]
    if historical:
        realized = [observed]
        warnings.append("Historical replay uses observed sales as demand and the supplied initial operating state as assumed conditions.")
    else:
        sampled = {}
        sources = set()
        # Independent series draws; the realized paths are shared across policies.
        for key, (history, _, _) in series.items():
            points, forecast_method = forecast_points(item, artifact, key, history, origin, config.days)
            draws, residual_method = demand_paths(history, origin, points, count, rng)
            sources.add(f"{forecast_method}: {residual_method}.")
            sampled[key] = draws
        realized = [
            {key: tuple(round(value * config.demand_multiplier) for value in draws[i]) for key, draws in sampled.items()}
            for i in range(count)
        ]
        warnings.extend(sorted(sources))
        warnings.append("Prospective paths are independent across series. Results depend on the simulated assumptions.")
    results, trajectories = {}, {}
    for policy in policies:
        runs = [
            replay(series, origin, path, policy, config.budget, config.capacity, config.service_level, config.seed + i)
            for i, path in enumerate(realized)
        ]
        metrics, paths = zip(*runs)
        results[policy] = summarize(metrics)
        trajectories[policy] = [
            {"day": day + 1, "stock": mean(point["stock"] for point in points),
             "lost": mean(point["lost"] for point in points)}
            for day, points in enumerate(zip(*paths))
        ]
    if any(result["receiving_breach_days"]["mean"] for result in results.values()):
        warnings.append("Combined dated receipts exceeded the selected receiving capacity on some simulated days.")
    delta = None
    if len(results) == 2:
        baseline = results["seasonal"]["operating_cost"]["mean"]
        if baseline:
            delta = 100 * (results["probabilistic"]["operating_cost"]["mean"] - baseline) / baseline
    return {
        "as_of": origin.isoformat(), "warnings": warnings, "paths_evaluated": count,
        "policies": results, "trajectories": trajectories, "operating_cost_delta_pct": delta,
    }
