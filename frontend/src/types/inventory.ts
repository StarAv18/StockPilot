export interface PlanInputs {
  budget: number;
  capacity: number;
  service_level: number | null;
  lead_time_override: number | null;
  seed: number;
}

export interface SimulationInputs extends PlanInputs {
  days: number;
  paths: number;
  demand_multiplier: number;
  shortage_cost_multiplier: number;
  mode: 'prospective' | 'historical';
}

interface Run {
  run_id: string;
  source: string;
  as_of: string;
  currency: string | null;
  warnings: string[];
}

export interface Recommendation {
  sku_id: string;
  location_id: string;
  lead_time: number;
  protection_days: number;
  inventory_position: number;
  on_hand: number;
  inbound: number;
  expected_demand: number;
  service_target: number;
  projected_service: number;
  safety_stock: number;
  order_up_to: number;
  desired: number;
  order: number;
  purchase_outlay: number;
  receiving_volume: number;
  unit_purchase_cost: number;
}

export interface Plan extends Run {
  config: PlanInputs;
  solver_status: string;
  objective: number | null;
  best_bound: number | null;
  purchase_outlay: number;
  receiving_volume: number;
  recommendations: Recommendation[];
}

export interface Metric {
  mean: number | null;
  p10: number | null;
  p90: number | null;
}

export type Policy = 'seasonal' | 'probabilistic';

export interface Simulation extends Run {
  config: SimulationInputs;
  paths_evaluated: number;
  policies: Partial<Record<Policy, Record<string, Metric>>>;
  trajectories: Partial<Record<Policy, { day: number; stock: number; lost: number }[]>>;
  operating_cost_delta_pct: number | null;
}

export interface Dashboard {
  inventory_value: number | null;
  plan: Plan | null;
  comparison: Simulation | null;
}
