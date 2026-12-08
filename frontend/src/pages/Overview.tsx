import { lazy, Suspense, useEffect, useState } from 'react';
import { Activity, ArrowUpRight, Boxes, ChartNoAxesCombined, CircleDollarSign, ShieldAlert } from 'lucide-react';

import { getForecast, getSeries, inventoryDashboard } from '../api/workspaces';
import type { Dashboard } from '../types/inventory';
import type { ForecastResult, SeriesDetail } from '../types/workspace';
import { SalesHistory } from '../components/SalesHistory';
import type { Workspace } from '../types/workspace';

const ForecastChart = lazy(() => import('../components/ForecastChart'));
const metrics = [
  { label: 'Inventory value', icon: Boxes, formula: 'On-hand units × unit purchase cost, summed across SKUs.' },
  { label: 'Projected fill rate', icon: Activity, formula: 'Simulated units fulfilled ÷ simulated units demanded.' },
  { label: 'High-risk SKUs', icon: ShieldAlert, formula: 'Count of SKU/location series with projected service below target.' },
  { label: 'Simulated cost delta', icon: CircleDollarSign, formula: 'Proposed policy operating cost minus baseline cost over the same period.' },
];

export function Overview({ workspace }: { workspace?: Workspace }) {
  const [dashboard, setDashboard] = useState<Dashboard>();
  const [outlook, setOutlook] = useState<{ forecast: ForecastResult; history: SeriesDetail }>();
  const [summaryError, setSummaryError] = useState(false);
  useEffect(() => {
    if (!workspace) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(15_000)]);
    inventoryDashboard(workspace.id, signal).then(data => {
      if (!controller.signal.aborted) setDashboard(data);
    }, () => {
      if (!controller.signal.aborted) setSummaryError(true);
    });
    const first = workspace.series[0];
    if (first) {
      Promise.all([getForecast(workspace.id, first, 14, signal), getSeries(workspace.id, first, signal)])
        .then(([forecast, history]) => {
          if (!controller.signal.aborted) setOutlook({ forecast, history });
        }, () => undefined);
    }
    return () => controller.abort();
  }, [workspace]);
  const risks = dashboard?.plan?.recommendations
    .filter(row => row.projected_service < row.service_target)
    .sort((a, b) => a.projected_service - b.projected_service);
  const orders = dashboard?.plan?.recommendations
    .filter(row => row.order > 0).sort((a, b) => b.order - a.order).slice(0, 5);
  const comparison = dashboard?.comparison;
  const fillRate = comparison?.policies.probabilistic?.fill_rate.mean;
  const currency = workspace?.currency;
  const inventoryValue = dashboard?.inventory_value;
  const labels = [
    inventoryValue == null ? null : `${inventoryValue.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${currency ?? 'currency units'}`,
    fillRate == null ? null : `${(fillRate * 100).toFixed(1)}%`,
    risks == null ? null : String(risks.length),
    comparison?.operating_cost_delta_pct == null ? null : `${comparison.operating_cost_delta_pct.toFixed(1)}%`,
  ];
  const lead = outlook?.forecast.series[0];
  return <>
    <section className="heading overview-hero" aria-labelledby="overview-title">
      <div>
        <h1 id="overview-title">Overview</h1>
        <p>Plan inventory against forecast demand, service targets and purchase limits.</p>
      </div>
      <div className="overview-actions">
        {workspace && <a className="overview-secondary" href="/forecasts">View forecasts <ArrowUpRight size={16} /></a>}
        <a className="primary" href="/data">View data setup <ArrowUpRight size={16} /></a>
      </div>
    </section>
    <section className="metrics" aria-label="Inventory indicators">
      {metrics.map(({label, icon: Icon, formula}, index) => <article className="card metric" key={label}>
        <span className="tile"><Icon size={17} /></span>
        <h2 title={formula}>{label}</h2>
        <p>{labels[index] ?? 'Not calculated'}</p>
      </article>)}
    </section>
    {summaryError && <p role="alert">The inventory summary is temporarily unavailable.</p>}
    {comparison && <p>{comparison.config.days} days · {comparison.paths_evaluated} {comparison.config.mode === 'historical' ? 'observed replay' : 'matched paths'} · Origin {comparison.as_of} ·
      Seed {comparison.config.seed} · <a className="text-link" href="/benchmark">View benchmark</a></p>}
    <div className="analysis-grid">
      <section className="card">
        <div className="card-head outlook-header"><div><h2>Demand outlook</h2><p>{lead ? `${outlook?.history.series.sku_id} / ${outlook?.history.series.location_id} · 14-day forecast` : 'Historical sales and forecast intervals'}</p></div>
          {lead && <a className="text-link" href="/forecasts">Forecasts <ArrowUpRight size={14} /></a>}
        </div>
        {lead && outlook ? <Suspense fallback={<p>Loading forecast chart…</p>}>
          <div className="overview-chart"><ForecastChart history={outlook.history.rows} points={lead.points} asOf={lead.as_of} /></div>
        </Suspense> : workspace ? <SalesHistory key={workspace.id} workspace={workspace} /> : <div className="chart-empty">
          <span className="tile"><ChartNoAxesCombined size={22} /></span>
          <strong>No sales history loaded</strong>
          <p>Load a dataset to plot historical sales.</p>
        </div>}
      </section>
      <section className="card">
        <div className="card-head"><h2>Inventory risk</h2><p>SKU-level shortage exposure</p></div>
        {risks ? <div className="card-head">
          {risks.length ? <ul className="overview-list">{risks.slice(0, 5).map(row => <li key={JSON.stringify([row.sku_id, row.location_id])}>
            <a className="text-link" href="/replenishment">{row.sku_id} / {row.location_id}</a> · {(row.projected_service * 100).toFixed(0)}% projected
          </li>)}</ul> : <p>All projected service levels meet their targets.</p>}
        </div> : <div className="risk-empty"><span className="tile"><ShieldAlert size={19} /></span>
          <strong>No risk estimates</strong><p>Risk estimates require demand paths and inventory positions.</p></div>}
      </section>
    </div>
    <section className="card recommendations">
      <div className="card-head"><h2>Replenishment recommendations</h2><p>Purchase quantities ranked by inventory need</p></div>
      {orders ? <div className="card-head">
        {orders.length ? <ul className="overview-list">{orders.map(row => <li key={JSON.stringify([row.sku_id, row.location_id])}>
          <a className="text-link" href="/replenishment">{row.sku_id} / {row.location_id}</a> · {row.order} units
        </li>)}</ul> : <p>The latest plan recommends no orders.</p>}
      </div> : <p className="table-empty">Recommendations appear after a feasible plan is calculated.</p>}
    </section>
  </>;
}
