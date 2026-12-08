from collections import defaultdict
from dataclasses import dataclass, field
from random import Random
from statistics import mean

from app.forecasting.features import DAY
from app.inventory.allocation import candidate, greedy, spend_for
from app.inventory.demand import demand_paths, empirical_quantile, seasonal_points


@dataclass
class Inventory:
    on_hand: int
    arrivals: dict[int, int] = field(default_factory=lambda: defaultdict(int))
    shortages_this_cycle: bool = False


def fulfill(on_hand, demand, receipt):
    served = min(on_hand + receipt, demand)
    return on_hand + receipt - served, served, demand - served


def replay(series, origin, realized, policy, budget, capacity, service, seed):
    """Daily receipts, demand, cost and review, in that order."""
    states, histories = {}, {}
    for key, (history, ops, _) in series.items():
        histories[key] = history.copy()
        state = states[key] = Inventory(ops.on_hand)
        if ops.inbound:
            state.arrivals[(ops.inbound_arrival_date - origin).days - 1] += ops.inbound
    totals = defaultdict(float)
    days = len(next(iter(realized.values())))
    rng = Random(seed)
    completed = successful = 0
    trajectory = []
    for day in range(days):
        when = origin + (day + 1) * DAY
        reviews = []
        receipt_volume = 0
        lost_today = 0
        for key, (_, ops, lead) in series.items():
            state = states[key]
            receipt = state.arrivals.pop(day, 0)
            receipt_volume += receipt * ops.unit_volume
            demand = realized[key][day]
            state.on_hand, served, lost = fulfill(state.on_hand, demand, receipt)
            histories[key][when] = served
            totals["demand"] += demand
            totals["fulfilled"] += served
            totals["lost"] += lost
            lost_today += lost
            totals["holding_cost"] += state.on_hand * ops.holding_cost_per_unit_day
            totals["shortage_cost"] += lost * ops.shortage_cost_per_unit
            totals["stock"] += state.on_hand
            totals["stockout_days"] += bool(lost)
            state.shortages_this_cycle |= bool(lost)
            if day % ops.review_period_days == 0:
                if day:
                    completed += 1
                    successful += not state.shortages_this_cycle
                state.shortages_this_cycle = False
                protection = lead + ops.review_period_days
                points = seasonal_points(histories[key], when, protection)
                if policy == "probabilistic":
                    sampled, _ = demand_paths(histories[key], when, points, 16, rng)
                else:
                    # Baseline carries zero additional safety stock.
                    sampled = [points]
                expected = [round(sum(path)) for path in sampled]
                reviews.append(candidate(
                    key, ops, expected, lead, state.on_hand, sum(state.arrivals.values()),
                    sum(units for due, units in state.arrivals.items() if due <= day + protection),
                    service or ops.target_cycle_service_level, baseline=policy == "seasonal",
                ))
        trajectory.append({"day": day + 1, "stock": sum(state.on_hand for state in states.values()), "lost": lost_today})
        totals["receiving_breach_days"] += receipt_volume > capacity
        if reviews:
            orders = greedy(reviews, budget, capacity)
            cash, _ = spend_for(reviews, orders)
            totals["purchase_outlay"] += cash / 10_000
            for row, quantity in zip(reviews, orders):
                if quantity:
                    states[row.key].arrivals[day + row.lead] += quantity
                    totals["ordering_cost"] += row.ops.fixed_order_cost
    metrics = {key: totals[key] for key in (
        "demand", "fulfilled", "lost", "holding_cost", "ordering_cost", "shortage_cost",
        "purchase_outlay", "stockout_days", "receiving_breach_days",
    )}
    metrics["operating_cost"] = sum(totals[name] for name in ("holding_cost", "ordering_cost", "shortage_cost"))
    metrics["fill_rate"] = totals["fulfilled"] / totals["demand"] if totals["demand"] else None
    metrics["cycle_service"] = successful / completed if completed else None
    metrics["average_stock"] = totals["stock"] / (days * len(series))
    return metrics, trajectory


def summarize(runs):
    summary = {}
    for key in runs[0]:
        values = [row[key] for row in runs if row[key] is not None]
        summary[key] = {
            "mean": mean(values), "p10": empirical_quantile(values, 0.1), "p90": empirical_quantile(values, 0.9)
        } if values else {"mean": None, "p10": None, "p90": None}
    return summary
