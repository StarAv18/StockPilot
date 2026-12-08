import { lazy, Suspense, useEffect, useState } from 'react';
import { getForecast, getSeries } from '../api/workspaces';
import type { ForecastMetrics, ForecastResult, SeriesDetail, Workspace } from '../types/workspace';

const Chart = lazy(() => import('../components/ForecastChart'));
const format = (value: number) => value.toFixed(2);
const percent = (value: number) => `${(value * 100).toFixed(1)}%`;

function Metrics({ label, metrics }: { label: string; metrics: ForecastMetrics }) {
  return <tr>
    <th scope="row">{label}</th><td>{metrics.n.toLocaleString()}</td>
    <td>{format(metrics.mae)}</td><td>{format(metrics.seasonal_mae)}</td><td>{format(metrics.moving_average_mae)}</td>
    <td>{metrics.pinball.map(format).join(' / ')}</td><td>{percent(metrics.coverage)}</td>
    <td>{metrics.calibration.map(percent).join(' / ')}</td>
  </tr>;
}

export function Forecasts({ workspace, restoring }: { workspace?: Workspace; restoring: boolean }) {
  const [index, setIndex] = useState(0);
  const [horizon, setHorizon] = useState(14);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; forecast: ForecastResult; history: SeriesDetail }>();
  const [error, setError] = useState<{ key: string; message: string }>();
  const selected = workspace?.series[index];
  const key = `${index}/${horizon}/${attempt}`;

  useEffect(() => {
    if (!workspace || !selected) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(25_000)]);
    Promise.all([getForecast(workspace.id, selected, horizon, signal), getSeries(workspace.id, selected, signal)])
      .then(([forecast, history]) => {
        if (!controller.signal.aborted) setResult({ key, forecast, history });
      }, reason => {
        if (!controller.signal.aborted) setError({ key, message: reason instanceof Error ? reason.message : 'Could not load the forecast.' });
      });
    return () => controller.abort();
  }, [workspace, selected, horizon, key]);

  const current = result?.key === key ? result : undefined;
  const forecast = current?.forecast.series[0];
  const evaluation = current?.forecast.evaluation;
  return <>
    <div className="heading"><div><h1>Forecasts</h1><p>Daily sales forecasts and uncertainty by SKU and location.</p></div></div>
    {!workspace ? <section className="card detail">
      <h2>{restoring ? 'Loading workspace…' : 'Waiting for inputs'}</h2>
      {!restoring && <a className="text-link" href="/data">View data setup</a>}
    </section> : <section className="card detail">
      <div className="forecast-controls">
        <label>SKU / location <select value={index} onChange={event => { setIndex(Number(event.target.value)); setAttempt(value => value + 1); }}>
          {workspace.series.map((series, i) => <option key={i} value={i}>{series.sku_id} / {series.location_id}</option>)}
        </select></label>
        <label>Horizon <select value={horizon} onChange={event => { setHorizon(Number(event.target.value)); setAttempt(value => value + 1); }}>
          {[7, 14, 28].map(days => <option key={days} value={days}>{days} days</option>)}
        </select></label>
      </div>
      {error?.key === key ? <div role="alert" className="message error">{error.message} <button onClick={() => setAttempt(value => value + 1)}>Retry</button></div>
        : forecast && current ? <>
          <h2>{forecast.method}</h2>
          <p>{current.forecast.source} · Forecast origin {forecast.as_of} · Units per day</p>
          <Suspense fallback={<p>Loading chart…</p>}>
            <Chart history={current.history.rows} points={forecast.points} asOf={forecast.as_of} />
          </Suspense>
          <details>
            <summary>Forecast values</summary>
            <div className="forecast-table"><table><thead><tr><th>Date</th><th>P10</th><th>P50</th><th>P90</th></tr></thead>
              <tbody>{forecast.points.map(point => <tr key={point.date}><th scope="row">{point.date}</th><td>{format(point.p10)}</td><td>{format(point.p50)}</td><td>{format(point.p90)}</td></tr>)}</tbody>
            </table></div>
          </details>
          <details>
            <summary>Forecast methodology</summary>
            <p>Version {forecast.version}. {evaluation ? `Training cutoff ${evaluation.train_end}. Negative values are clipped to zero and crossed quantiles are sorted.${evaluation.interval_calibration === 'validation residual adjustment'
                ? ' The daily interval is adjusted using validation errors. The median stays fixed.' : ''}` :
              'Repeats the last observed week and estimates the interval using historical week-over-week errors. No held-out evaluation is reported for this workspace.'}</p>
            <p>Daily intervals describe marginal uncertainty. Stockouts can cause sales to understate demand.</p>
          </details>
          {evaluation && <section aria-label="Held-out evaluation">
            <h2>Held-out evaluation</h2>
            <p>{evaluation.source} · Targets after {evaluation.validation_end} through {evaluation.test_end} · Nominal coverage 80%</p>
            <div className="forecast-table"><table>
              <thead><tr><th>Lead time</th><th>Targets</th><th>LightGBM MAE</th><th>Seasonal MAE</th><th>Moving average MAE</th><th>Pinball P10 / P50 / P90</th><th>Coverage</th><th>Calibration P10 / P50 / P90</th></tr></thead>
              <tbody>
                <Metrics label="All leads" metrics={evaluation.aggregate} />
                {evaluation.by_horizon[horizon] && <Metrics label={`Day ${horizon}`} metrics={evaluation.by_horizon[horizon]} />}
              </tbody>
            </table></div>
          </section>}
        </> : <p role="status">Generating forecast…</p>}
    </section>}
  </>;
}
