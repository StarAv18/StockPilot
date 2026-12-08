import { Activity, ArrowUpRight, Boxes, ChartNoAxesCombined, CircleDollarSign, ShieldAlert } from 'lucide-react';

import { SalesHistory } from '../components/SalesHistory';
import type { Workspace } from '../types/workspace';

const metrics = [
  { label: 'Inventory value', icon: Boxes, formula: 'On-hand units × unit purchase cost, summed across SKUs.' },
  { label: 'Projected fill rate', icon: Activity, formula: 'Simulated units fulfilled ÷ simulated units demanded.' },
  { label: 'High-risk SKUs', icon: ShieldAlert, formula: 'Count of SKUs above the workspace shortage-risk threshold.' },
  { label: 'Simulated cost delta', icon: CircleDollarSign, formula: 'Proposed policy operating cost minus baseline cost over the same period.' },
];

export function Overview({ workspace }: { workspace?: Workspace }) {
  return <>
    <div className="heading">
      <div><h1>Overview</h1><p>Monitor demand, inventory risk and replenishment from one workspace.</p></div>
      <a className="primary" href="/data">View data setup <ArrowUpRight size={16} /></a>
    </div>
    <section className="metrics" aria-label="Inventory indicators">
      {metrics.map(({label, icon: Icon, formula}) => <article className="card metric" key={label}>
        <span className="tile"><Icon size={17} /></span>
        <h2 title={formula}>{label}</h2>
        <p>Not calculated</p>
      </article>)}
    </section>
    <div className="analysis-grid">
      <section className="card">
        <div className="card-head"><h2>Demand outlook</h2><p>{workspace ? 'Historical units sold by SKU and location' : 'Historical sales and forecast intervals'}</p></div>
        {workspace ? <SalesHistory key={workspace.id} workspace={workspace} /> : <div className="chart-empty">
          <span className="tile"><ChartNoAxesCombined size={22} /></span>
          <strong>No sales history loaded</strong>
          <p>Load a dataset to plot historical sales.</p>
        </div>}
      </section>
      <section className="card">
        <div className="card-head"><h2>Inventory risk</h2><p>SKU-level shortage exposure</p></div>
        <div className="risk-empty"><span className="tile"><ShieldAlert size={19} /></span>
          <strong>No risk estimates</strong><p>Risk estimates require demand paths and inventory positions.</p></div>
      </section>
    </div>
    <section className="card recommendations">
      <div className="card-head"><h2>Replenishment recommendations</h2><p>Purchase quantities ranked by inventory need</p></div>
      <p className="table-empty">Recommendations appear after a feasible plan is calculated.</p>
    </section>
  </>;
}
