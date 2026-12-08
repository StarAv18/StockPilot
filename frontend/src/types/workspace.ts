export interface SeriesInfo {
  sku_id: string;
  location_id: string;
  row_count: number;
  start_date: string;
  end_date: string;
  missing_dates: number;
  total_units: number;
  zero_sales_days: number;
}

export interface Workspace {
  id: string;
  source: 'Synthetic demo' | 'Uploaded sales';
  sales_provenance: 'simulated' | 'observed sales';
  operations_provenance: 'simulated' | 'user-entered' | 'not supplied';
  created_at: string;
  expires_at: string;
  input_hash: string;
  seed: number | null;
  currency: string | null;
  row_count: number;
  rejected_rows: number;
  sku_count: number;
  location_count: number;
  start_date: string;
  end_date: string;
  missing_dates: number;
  operations_count: number;
  series: SeriesInfo[];
}

export interface SalesRow {
  date: string;
  units_sold: number;
  selling_price: number | null;
  currency: string | null;
}

export interface Operations {
  sku_id: string;
  location_id: string;
  on_hand: number;
  inbound: number;
  inbound_arrival_date: string | null;
  backorders: number;
  lead_time_days: number;
  review_period_days: number;
  unit_purchase_cost: number;
  holding_cost_per_unit_day: number;
  shortage_cost_per_unit: number;
  fixed_order_cost: number;
  unit_volume: number;
  target_cycle_service_level: number;
}

export interface SeriesDetail {
  series: SeriesInfo;
  rows: SalesRow[];
  operations: Operations | null;
}

export interface CsvIssue {
  file: string;
  row: number;
  column: string;
  message: string;
}
