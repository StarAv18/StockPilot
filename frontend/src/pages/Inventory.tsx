import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { calculatePlan, runExport, simulateInventory } from '../api/workspaces';
import type { Metric, Plan, PlanInputs, Policy, Simulation, SimulationInputs } from '../types/inventory';
import type { Workspace } from '../types/workspace';

const Trajectory = lazy(() => import('../components/InventoryTrajectory'));
export const number = (value: number | null | undefined, digits = 1) =>
  value == null ? '—' : value.toLocaleString(undefined, { maximumFractionDigits: digits });
const percentage = (value: number | null | undefined) => value == null ? '—' : `${number(value * 100)}%`;

const metricLabels: [string, string][] = [
  ['operating_cost', 'Operating cost'], ['holding_cost', 'Holding cost'], ['ordering_cost', 'Ordering cost'],
  ['shortage_cost', 'Lost-sales penalty'], ['purchase_outlay', 'Purchase outlay'],
  ['fill_rate', 'Fill rate'], ['cycle_service', 'Cycle service'], ['stockout_days', 'Stockout series-days'],
  ['average_stock', 'Mean on-hand units per series'], ['lost', 'Lost units'],
  ['receiving_breach_days', 'Receiving-capacity breach days'],
];

function metricValue(key: string, value: number | null) {
  return key === 'fill_rate' || key === 'cycle_service' ? percentage(value) : number(value, 2);
}

function Metrics({ first, second, firstLabel, secondLabel }: {
  first: Record<string, Metric>; second?: Record<string, Metric>; firstLabel: string; secondLabel: string;
}) {
  return <div className="forecast-table" tabIndex={0} role="region" aria-label="Simulation metrics"><table>
    <thead><tr><th>Measure</th><th>{firstLabel} mean</th><th>{firstLabel} P10–P90</th>
      {second && <><th>{secondLabel} mean</th><th>{secondLabel} P10–P90</th><th>Difference</th></>}</tr></thead>
    <tbody>{metricLabels.map(([key, label]) => {
      const a = first[key], b = second?.[key];
      const difference = a.mean == null || b?.mean == null ? null : b.mean - a.mean;
      return <tr key={key}><th scope="row">{label}</th><td>{metricValue(key, a.mean)}</td>
        <td>{metricValue(key, a.p10)} – {metricValue(key, a.p90)}</td>
        {b && <><td>{metricValue(key, b.mean)}</td><td>{metricValue(key, b.p10)} – {metricValue(key, b.p90)}</td>
          <td>{key === 'fill_rate' || key === 'cycle_service' ?
            (difference == null ? '—' : `${number(difference * 100, 2)} pp`) : number(difference, 2)}</td></>}
      </tr>;
    })}</tbody>
  </table></div>;
}

function PlanTable({ result }: { result: Plan }) {
  const [filter, setFilter] = useState('');
  const matches = result.recommendations.filter(row =>
    `${row.sku_id} ${row.location_id}`.toLowerCase().includes(filter.trim().toLowerCase()));
  return <>
    <h2>Order recommendations</h2>
    <p>{result.solver_status.replaceAll('_', ' ')} · Purchase outlay {number(result.purchase_outlay, 2)} {result.currency ?? 'currency units'} ·
      Unused budget {number(Math.max(0, result.config.budget - result.purchase_outlay), 2)} · Receiving volume {number(result.receiving_volume, 2)}</p>
    {result.objective != null && <p>Expected cost proxy {number(result.objective, 2)} · Solver bound {number(result.best_bound, 2)}</p>}
    <label className="inventory-search">Filter SKU or location <input type="search" value={filter} onChange={event => setFilter(event.target.value)} /></label>
    <div className="forecast-table" tabIndex={0} role="region" aria-label="Order recommendation table"><table>
      <thead><tr>{['SKU / location', 'On hand', 'Inbound', 'Position', 'Protection', 'Expected units', 'Safety stock', 'Order-up-to',
        'Desired', 'Order', 'Unit cost', 'Outlay', 'Service projection'].map(label => <th key={label}>{label}</th>)}</tr></thead>
      <tbody>{matches.map(row => <tr key={`${row.sku_id}/${row.location_id}`}>
        <th scope="row">{row.sku_id} / {row.location_id}</th>
        <td>{row.on_hand}</td><td>{row.inbound}</td><td>{row.inventory_position}</td><td>{row.protection_days} days</td>
        <td>{number(row.expected_demand)}</td><td>{number(row.safety_stock)}</td><td>{row.order_up_to}</td>
        <td>{row.desired}</td><td><strong>{row.order}</strong></td><td>{number(row.unit_purchase_cost, 2)}</td>
        <td>{number(row.purchase_outlay, 2)}</td><td>{percentage(row.projected_service)} / {percentage(row.service_target)} target</td>
      </tr>)}</tbody>
    </table></div>
    {!matches.length && <p>No matching series.</p>}
  </>;
}

export function InventoryPage({ workspace, page, restoring }: {
  workspace?: Workspace; page: 'plan' | 'scenario' | 'benchmark'; restoring: boolean;
}) {
  const [plan, setPlan] = useState<Plan>();
  const [result, setResult] = useState<Simulation>();
  const [reference, setReference] = useState<Simulation>();
  const [historical, setHistorical] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | undefined>(undefined);
  useEffect(() => () => active.current?.abort(), []);
  const planning = page === 'plan';
  const scenario = page === 'scenario';
  const title = planning ? 'Replenishment' : scenario ? 'Scenario Lab' : 'Benchmark';
  const outcome = plan ?? result;

  function clear() {
    setPlan(undefined);
    setResult(undefined);
    setReference(undefined);
    setError('');
  }

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!workspace || busy) return;
    clear();
    setBusy(true);
    const fields = new FormData(event.currentTarget);
    const optional = (key: string) => fields.get(key) ? Number(fields.get(key)) : null;
    const config: PlanInputs = {
      budget: Number(fields.get('budget')), capacity: Number(fields.get('capacity')),
      service_level: optional('service') == null ? null : Number(fields.get('service')) / 100,
      lead_time_override: optional('lead'), seed: Number(fields.get('seed')),
    };
    const controller = new AbortController();
    active.current = controller;
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(60_000)]);
    try {
      if (planning) {
        setPlan(await calculatePlan(workspace.id, config, signal));
      } else {
        const inputs: SimulationInputs = {
          ...config, days: historical ? 28 : Number(fields.get('days')), paths: historical ? 1 : Number(fields.get('paths')),
          demand_multiplier: scenario ? Number(fields.get('demand')) : 1,
          shortage_cost_multiplier: scenario ? Number(fields.get('shortage')) : 1,
          mode: historical ? 'historical' : 'prospective',
        };
        const policy = scenario ? fields.get('policy') as Policy : null;
        if (scenario) {
          const base = await simulateInventory(workspace.id, {
            ...inputs, demand_multiplier: 1, shortage_cost_multiplier: 1, lead_time_override: null,
          }, policy, signal);
          setReference(base);
        }
        setResult(await simulateInventory(workspace.id, inputs, policy, signal));
      }
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'The calculation failed.');
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  const policy = result?.policies.probabilistic ? 'probabilistic' : 'seasonal';
  const baseline = scenario ? reference?.policies[policy] : result?.policies.seasonal;
  const comparison = result?.policies[policy];
  const referencePath = scenario ? reference?.trajectories[policy] : result?.trajectories.seasonal;
  const chart = result?.trajectories[policy]?.map((row, index) => ({
    day: row.day, current: row.stock, lost: row.lost, baseline: referencePath?.[index]?.stock,
  }));

  return <>
    <div className="heading"><div><h1>{title}</h1><p>{planning ? 'Allocate purchase orders within budget and receiving limits.' :
      scenario ? 'Compare baseline conditions with changes in demand, lead time and shortage cost.' :
        'Compare seasonal and probabilistic policies on matched demand paths.'}</p></div></div>
    {!workspace || workspace.operations_count === 0 ? <section className="card detail">
      <h2>{restoring ? 'Loading workspace…' : 'Operating inputs required'}</h2>
      <p>Load the synthetic demo or upload sales and an operations CSV.</p>
      <a className="text-link" href="/data">View data setup</a>
    </section> : <>
      <form className="card detail" onSubmit={event => void run(event)} onReset={() => {
        clear();
        setHistorical(false);
      }}>
        <fieldset disabled={busy} className="inventory-fields">
          <label>Budget ({workspace.currency ?? 'currency units'}) <input name="budget" type="number" min="0" max="1000000000" step="0.01" defaultValue="10000" required /></label>
          <label>Receiving capacity <input name="capacity" type="number" min="0" max="1000000000" step="0.01" defaultValue="5000" required /></label>
          <label>Service target (%) <input name="service" type="number" min="1" max="99" step="0.1" placeholder="From operations" /></label>
          <label>Override lead time (days) <input name="lead" type="number" min="1" max="27" placeholder="From operations" /></label>
          <label>Seed <input name="seed" type="number" min="0" max="4294967295" defaultValue="42" required /></label>
          {!planning && <>
            {!scenario && <label>Demand source <select value={historical ? 'historical' : 'prospective'} onChange={event => setHistorical(event.target.value === 'historical')}>
              <option value="prospective">Forecast paths</option><option value="historical">Last 28 observed days</option>
            </select></label>}
            <label>Simulation days <input name="days" type="number" min="1" max="28" defaultValue="28" disabled={historical} required /></label>
            <label>Paths <input name="paths" type="number" min="1" max="100" defaultValue="8" disabled={historical} required /></label>
          </>}
          {scenario && <>
            <label>Policy <select name="policy"><option value="probabilistic">Probabilistic</option><option value="seasonal">Seasonal</option></select></label>
            <label>Demand multiplier <input name="demand" type="number" min="0" max="3" step="0.05" defaultValue="1.2" required /></label>
            <label>Shortage penalty multiplier <input name="shortage" type="number" min="0" max="3" step="0.05" defaultValue="1" required /></label>
          </>}
        </fieldset>
        <div className="inventory-actions">
          <button className="primary" type="submit" disabled={busy}>{busy ? 'Calculating…' : planning ? 'Solve plan' : scenario ? 'Apply scenario' : 'Run benchmark'}</button>
          <button type="reset" className="reset" disabled={busy}>Reset inputs</button>
        </div>
      </form>
      {busy && <p role="status">Calculating inventory results…</p>}
      {error && <p role="alert" className="message error">{error}</p>}
      {outcome && <section className="card detail inventory-result">
        <p>{outcome.source} · Origin {outcome.as_of} · Budget {number(outcome.config.budget, 2)} ·
          Receiving capacity {number(outcome.config.capacity, 2)} · Lead time {outcome.config.lead_time_override ?? 'from operations'}</p>
        {plan && <PlanTable result={plan} />}
        {result && comparison && <>
          <h2>{scenario ? 'Scenario comparison' : 'Policy comparison'}</h2>
          <p>{result.config.days} days · {result.paths_evaluated} {result.config.mode === 'historical' ? 'observed replay' : 'simulated paths'} ·
            Seed {result.config.seed} · Costs in {result.currency ?? 'currency units'}</p>
          {result.operating_cost_delta_pct != null && <p>Operating cost change vs seasonal policy: {number(result.operating_cost_delta_pct, 2)}%</p>}
          {chart && <Suspense fallback={<p>Loading trajectory…</p>}><Trajectory data={chart} /></Suspense>}
          <Metrics first={baseline ?? comparison} second={baseline ? comparison : undefined}
            firstLabel={scenario ? 'Base' : 'Seasonal'} secondLabel={scenario ? 'Stress' : 'Probabilistic'} />
        </>}
        <ul className="inventory-notes">{outcome.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>
        <div className="inventory-actions">
          <a className="text-link" href={runExport(workspace.id, outcome.run_id)} download>Export CSV</a>
          {reference && <a className="text-link" href={runExport(workspace.id, reference.run_id)} download>Export baseline CSV</a>}
        </div>
      </section>}
    </>}
  </>;
}
