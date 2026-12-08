from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from math import ceil
from statistics import mean

from ortools.sat.python import cp_model

from app.inventory.demand import empirical_quantile
from app.schemas.workspace import Operations

SCALE = 10_000
MAX_DESIRED = 28_000_000


def scaled(value, rounding=ROUND_HALF_UP):
    return int((Decimal(str(value)) * SCALE).to_integral_value(rounding=rounding))


@dataclass
class Candidate:
    key: tuple[str, str]
    ops: Operations
    demand: list[int]
    lead: int
    protection: int
    position: int
    available: int
    target: int
    desired: int
    service: float


def candidate(key, ops, demand, lead, on_hand, inbound, available_inbound, service, baseline=False):
    protection = lead + ops.review_period_days
    expected = mean(demand)
    target = ceil(expected) if baseline else empirical_quantile(demand, service)
    position = on_hand + inbound - ops.backorders
    return Candidate(key, ops, demand, lead, protection, position, on_hand + available_inbound,
                     target, min(MAX_DESIRED, max(0, ceil(target - position))), service)


def limits(item):
    return tuple(scaled(value, ROUND_CEILING) for value in (
        item.ops.unit_purchase_cost, item.ops.fixed_order_cost, item.ops.unit_volume,
    ))


def spend_for(items, quantities):
    costs = [limits(item) for item in items]
    cost = sum(q * unit + (fixed if q else 0) for q, (unit, fixed, _) in zip(quantities, costs))
    volume = sum(q * units for q, (_, _, units) in zip(quantities, costs))
    return cost, volume


def greedy(items, budget, capacity):
    cash, volume = scaled(budget, ROUND_FLOOR), scaled(capacity, ROUND_FLOOR)
    quantities = [0] * len(items)
    priorities = sorted(range(len(items)), key=lambda i: (
        -sum(max(0, value - items[i].available) for value in items[i].demand)
        * items[i].ops.shortage_cost_per_unit / (len(items[i].demand) * items[i].ops.unit_purchase_cost),
        items[i].key,
    ))
    for i in priorities:
        item = items[i]
        unit, fixed, cube = limits(item)
        quantity = min(item.desired, max(0, (cash - fixed) // unit), volume // cube)
        if quantity:
            quantities[i] = quantity
            cash -= quantity * unit + fixed
            volume -= quantity * cube
    return quantities


def optimize(items, budget, capacity, timeout=5.0):
    model = cp_model.CpModel()
    cash, volume, objective, quantities = [], [], [], []
    objective_limit = 0
    for i, item in enumerate(items):
        quantity = model.new_int_var(0, item.desired, f"q_{i}")
        placed = model.new_bool_var(f"order_{i}")
        model.add(quantity <= item.desired * placed)
        model.add(quantity >= placed)
        quantities.append(quantity)
        unit, fixed, cube = limits(item)
        cash.append(unit * quantity + fixed * placed)
        volume.append(cube * quantity)
        ordering = fixed * len(item.demand)
        objective.append(ordering * placed)
        objective_limit += ordering
        shortage_cost = scaled(item.ops.shortage_cost_per_unit)
        holding_cost = scaled(item.ops.holding_cost_per_unit_day * item.protection)
        for j, demand in enumerate(item.demand):
            short = model.new_int_var(0, demand, f"short_{i}_{j}")
            excess = model.new_int_var(0, item.available + item.desired, f"excess_{i}_{j}")
            model.add(short >= demand - item.available - quantity)
            model.add(excess >= item.available + quantity - demand)
            objective.append(shortage_cost * short + holding_cost * excess)
            objective_limit += shortage_cost * demand + holding_cost * (item.available + item.desired)
    if objective_limit >= 2**62:
        return greedy(items, budget, capacity), "GREEDY_FALLBACK", None, "Inputs exceed the solver's safe objective range."
    model.add(sum(cash) <= scaled(budget, ROUND_FLOOR))
    model.add(sum(volume) <= scaled(capacity, ROUND_FLOOR))
    model.minimize(sum(objective))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = timeout
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 42
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        reason = f"CP-SAT returned {solver.status_name(status)}. A feasible greedy allocation is shown."
        return greedy(items, budget, capacity), "GREEDY_FALLBACK", None, reason
    values = [solver.value(quantity) for quantity in quantities]
    divisor = SCALE * len(items[0].demand)
    bounds = {"objective": solver.objective_value / divisor, "best_bound": solver.best_objective_bound / divisor}
    return values, solver.status_name(status), bounds, None
