import { useState, type FormEvent } from 'react';
import { Database, Download, Upload } from 'lucide-react';
import { createWorkspace, RequestError } from '../api/workspaces';
import { SalesHistory } from '../components/SalesHistory';
import type { Workspace } from '../types/workspace';

const salesTemplate = 'date,sku_id,location_id,units_sold,selling_price,currency\n2025-01-01,SKU-001,LOC-1,12,9.50,USD\n2025-01-02,SKU-001,LOC-1,0,9.50,USD\n';
const operationsTemplate = 'sku_id,location_id,on_hand,inbound,inbound_arrival_date,backorders,lead_time_days,review_period_days,unit_purchase_cost,holding_cost_per_unit_day,shortage_cost_per_unit,fixed_order_cost,unit_volume,target_cycle_service_level\nSKU-001,LOC-1,20,0,,0,3,7,4,0.01,8,5,1,0.95\n';
const template = (content: string) => `data:text/csv;charset=utf-8,${encodeURIComponent(content)}`;
const count = new Intl.NumberFormat();

export function Data({ workspace, onChange, restoring, onBusy }: {
  workspace?: Workspace; onChange: (workspace: Workspace) => void; restoring: boolean; onBusy: (busy: boolean) => void;
}) {
  const [busy, setBusy] = useState<'demo' | 'upload'>();
  const [failure, setFailure] = useState<RequestError | Error>();
  const [notice, setNotice] = useState('');
  const issueRows = failure instanceof RequestError ? failure.details : [];

  async function load(action: 'demo' | 'upload', body?: FormData) {
    setBusy(action);
    onBusy(true);
    setFailure(undefined);
    setNotice('');
    try {
      const next = await createWorkspace(workspace?.id, body);
      onChange(next);
      setNotice(`${next.source} loaded. ${count.format(next.row_count)} validated rows.`);
    } catch (error) {
      setFailure(error instanceof Error ? error : new Error('Unable to load workspace.'));
    } finally {
      setBusy(undefined);
      onBusy(false);
    }
  }

  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = new FormData(event.currentTarget);
    const ops = body.get('operations');
    if (ops instanceof File && !ops.name) body.delete('operations');
    void load('upload', body);
  }

  return <>
    <div className="heading"><div><h1>Data</h1><p>Load sales, inspect data quality, and review operating inputs by SKU and location.</p></div></div>
    <div className="data-grid">
      <section className="card detail">
        <span className="tile"><Database size={20} /></span>
        <h2>Synthetic demo</h2>
        <p>Explore seeded sales and simulated operating inputs across 20 SKU-location series.</p>
        <button type="button" className="primary" disabled={!!busy || restoring} onClick={() => void load('demo')}>
          {busy === 'demo' ? 'Loading demo…' : 'Load demo'}
        </button>
      </section>
      <section className="card detail">
        <span className="tile"><Upload size={20} /></span>
        <h2>Upload sales</h2>
        <p>Upload CSV files up to 5 MB each. Use sample or non-confidential data. Workspaces expire after one hour.</p>
        <form className="upload" onSubmit={upload}>
          <label className="input-label">Sales CSV<input type="file" name="sales" accept=".csv,text/csv" required disabled={!!busy || restoring} /></label>
          <label className="input-label">Operations CSV (optional)<input type="file" name="operations" accept=".csv,text/csv" disabled={!!busy || restoring} /></label>
          <button className="primary" disabled={!!busy || restoring}>{busy === 'upload' ? 'Validating…' : 'Validate and load'}</button>
          <div className="downloads">
            <a className="text-link" href={template(salesTemplate)} download="stockpilot-sales-template.csv"><Download size={15} /> Sales template</a>
            <a className="text-link" href={template(operationsTemplate)} download="stockpilot-operations-template.csv"><Download size={15} /> Operations template</a>
          </div>
        </form>
      </section>
    </div>
    {notice && <p className="message" role="status">{notice}</p>}
    {failure && <div className="message error" role="alert">
      <strong>{failure.message}</strong>
      {issueRows.length > 0 && <ul>{issueRows.map((issue, i) => <li key={i}>{issue.file}, row {issue.row}{issue.column ? ` · ${issue.column}` : ''} — {issue.message}</li>)}</ul>}
      {issueRows.length > 0 && <p>Validation rejects the entire upload. Up to 20 issues are shown.</p>}
    </div>}
    {workspace && <>
      <section className="card detail report">
        <h2>Workspace summary</h2>
        <dl className="operations">
          <div><dt>Source</dt><dd>{workspace.source}</dd></div>
          <div><dt>Validated rows</dt><dd>{count.format(workspace.row_count)}</dd></div>
          <div><dt>Rejected rows</dt><dd>{workspace.rejected_rows}</dd></div>
          <div><dt>SKUs</dt><dd>{workspace.sku_count}</dd></div>
          <div><dt>Locations</dt><dd>{workspace.location_count}</dd></div>
          <div><dt>Dates</dt><dd>{workspace.start_date} to {workspace.end_date}</dd></div>
          <div><dt>Missing dates</dt><dd>{count.format(workspace.missing_dates)}</dd></div>
          <div><dt>Currency</dt><dd>{workspace.currency ?? 'Unspecified'}</dd></div>
          <div><dt>Sales provenance</dt><dd>{workspace.sales_provenance}</dd></div>
          <div><dt>Operations provenance</dt><dd>{workspace.operations_provenance} · {workspace.operations_count} series</dd></div>
          {workspace.seed !== null && <div><dt>Demo seed</dt><dd>{workspace.seed}</dd></div>}
        </dl>
        <p>Missing dates are unknown. A recorded zero indicates zero sales. Stockouts can cause observed sales to undercount demand.</p>
      </section>
      <section className="card report">
        <div className="card-head"><h2>Historical sales</h2><p>Explore sales and operations for a selected series.</p></div>
        <SalesHistory key={workspace.id} workspace={workspace} preview />
      </section>
    </>}
  </>;
}
