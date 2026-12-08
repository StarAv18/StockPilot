import { lazy, Suspense, useEffect, useState } from 'react';
import { getSeries } from '../api/workspaces';
import type { SeriesDetail, Workspace } from '../types/workspace';

const dayMs = 86_400_000;
const numbers = new Intl.NumberFormat();
const SalesChart = lazy(() => import('./SalesChart'));

export function SalesHistory({ workspace, preview = false }: { workspace: Workspace; preview?: boolean }) {
  const [index, setIndex] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ index: number; attempt: number; data?: SeriesDetail; error?: string }>();
  const series = workspace.series[index];

  useEffect(() => {
    const controller = new AbortController();
    getSeries(workspace.id, series, AbortSignal.any([controller.signal, AbortSignal.timeout(15_000)]))
      .then(data => setResult({ index, attempt, data }))
      .catch(error => {
        if (!controller.signal.aborted) setResult({ index, attempt, error: error.message || 'Unable to load sales.' });
      });
    return () => controller.abort();
  }, [workspace.id, series, index, attempt]);

  const current = result?.index === index && result.attempt === attempt ? result : undefined;
  const detail = current?.data;
  const points: { day: number; units: number | null }[] = [];
  for (const row of detail?.rows ?? []) {
    const day = Date.parse(row.date);
    const previous = points.at(-1);
    if (previous && day - previous.day > dayMs) points.push({ day: previous.day + dayMs, units: null });
    points.push({ day, units: row.units_sold });
  }

  return <div className="history">
    <label className="input-label">SKU and location
      <select value={index} onChange={event => setIndex(Number(event.target.value))}>
        {workspace.series.map((item, i) => <option key={i} value={i}>{item.sku_id} · {item.location_id}</option>)}
      </select>
    </label>
    {!current && <p role="status">Loading sales history…</p>}
    {current?.error && <div className="message error" role="alert">{current.error} <button onClick={() => setAttempt(attempt + 1)}>Retry</button></div>}
    {detail && <>
      <div className="history-meta">
        <span>{numbers.format(series.total_units)} units sold</span>
        <span>{numbers.format(series.zero_sales_days)} recorded zero-sales days</span>
        <span>{numbers.format(series.missing_dates)} missing dates</span>
      </div>
      <div className="chart" role="img" aria-label={`Daily units sold for ${series.sku_id} at ${series.location_id}, ${detail.rows[0].date} to ${detail.rows.at(-1)?.date}. Missing dates appear as gaps.`}>
        <Suspense fallback={<p role="status">Loading chart…</p>}>
          <SalesChart points={points} showDots={detail.rows.length <= 30} />
        </Suspense>
      </div>
      <p className="chart-caption"><span className="line-key" /> Units sold · {detail.rows[0].date} to {detail.rows.at(-1)?.date}{detail.rows.length < series.row_count ? ` · latest ${detail.rows.length} records` : ''}</p>
      {preview && <>
        <h3>Sales preview</h3>
        <div className="table-wrap" tabIndex={0} aria-label="Sales preview table">
          <table>
            <thead><tr><th scope="col">Date</th><th scope="col">Units sold</th><th scope="col">Selling price</th></tr></thead>
            <tbody>{detail.rows.slice(-10).reverse().map(row => <tr key={row.date}><td>{row.date}</td><td>{numbers.format(row.units_sold)}</td><td>{row.selling_price === null ? '—' : [row.currency ?? workspace.currency, numbers.format(row.selling_price)].filter(Boolean).join(' ')}</td></tr>)}</tbody>
          </table>
        </div>
        <h3>Operating inputs</h3>
        {detail.operations ? <dl className="operations">
          {Object.entries(detail.operations).filter(([key]) => key !== 'sku_id' && key !== 'location_id').map(([key, value]) =>
            <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{value === null ? '—' : typeof value === 'number' ? numbers.format(value) : value}</dd></div>)}
        </dl> : <p>No operating inputs were supplied for this series.</p>}
      </>}
    </>}
  </div>;
}
