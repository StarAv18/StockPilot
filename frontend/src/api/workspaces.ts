import type { Dashboard, Plan, PlanInputs, Policy, Simulation, SimulationInputs } from '../types/inventory';
import type { CsvIssue, ForecastResult, SeriesDetail, SeriesInfo, Workspace } from '../types/workspace';

const base = '/api/v1/workspaces';
export const workspaceKey = 'stockpilot.workspace';

export class RequestError extends Error {
  constructor(public status: number, message: string, public details: CsvIssue[] = []) {
    super(message);
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(base + path, {
    signal: AbortSignal.timeout(25_000),
    ...options,
    headers: { Accept: 'application/json', ...options?.headers },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new RequestError(response.status, payload?.message ?? 'The workspace request failed.',
      Array.isArray(payload?.details) ? payload.details : []);
  }
  return response.status === 204 ? undefined as T : response.json();
}

export function openWorkspace(id: string, signal: AbortSignal) {
  return request<Workspace>(`/${encodeURIComponent(id)}/summary`, { signal });
}

export function getSeries(id: string, series: SeriesInfo, signal: AbortSignal) {
  const query = new URLSearchParams({ sku_id: series.sku_id, location_id: series.location_id });
  return request<SeriesDetail>(`/${encodeURIComponent(id)}/series?${query}`, { signal });
}

export function createWorkspace(old: string | undefined, body?: FormData) {
  const headers = old ? { 'X-Replace-Workspace': old } : undefined;
  return request<Workspace>(body ? '/upload' : '/demo', { method: 'POST', body, headers });
}

export function removeWorkspace(id: string) {
  return request<void>(`/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export function getForecast(id: string, series: SeriesInfo, horizon: number, signal: AbortSignal) {
  return request<ForecastResult>(`/${encodeURIComponent(id)}/forecast`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sku_ids: [series.sku_id], location_id: series.location_id, horizon }),
    signal,
  });
}

export function calculatePlan(id: string, inputs: PlanInputs, signal: AbortSignal) {
  return request<Plan>(`/${encodeURIComponent(id)}/plan`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(inputs), signal,
  });
}

export function simulateInventory(id: string, inputs: SimulationInputs, policy: Policy | null, signal: AbortSignal) {
  const route = policy ? 'simulate' : 'benchmark';
  return request<Simulation>(`/${encodeURIComponent(id)}/${route}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(policy ? { ...inputs, policy } : inputs), signal,
  });
}

export function inventoryDashboard(id: string, signal: AbortSignal) {
  return request<Dashboard>(`/${encodeURIComponent(id)}/dashboard`, { signal });
}

export function runExport(id: string, runId: string) {
  return `${base}/${encodeURIComponent(id)}/export?${new URLSearchParams({ run_id: runId })}`;
}
