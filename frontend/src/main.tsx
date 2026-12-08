import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ArrowRight, Circle, Layers3, Menu, RefreshCw } from 'lucide-react';
import '@fontsource-variable/inter';
import './style.css';
import { readStatus } from './api/status';
import { navigation } from './components/navigation';
import { Overview } from './pages/Overview';
import { InventoryPage } from './pages/Inventory';
import { Forecasts } from './pages/Forecasts';
import { Data } from './pages/Data';
import { openWorkspace, removeWorkspace, RequestError, workspaceKey } from './api/workspaces';
import type { Workspace } from './types/workspace';

function App() {
  const path = location.pathname.replace(/\/$/, '') || '/';
  const page = navigation.find((entry) => entry.path === path) ?? navigation[0];
  const drawer = useRef<HTMLDialogElement>(null);
  const [attempt, setAttempt] = useState(0);
  const [status, setStatus] = useState<Awaited<ReturnType<typeof readStatus>>>();
  const [error, setError] = useState(false);

  const [workspace, setWorkspace] = useState<Workspace>();
  const [savedId, setSavedId] = useState(() => sessionStorage.getItem(workspaceKey));
  const [workspaceError, setWorkspaceError] = useState('');
  const [workspaceAttempt, setWorkspaceAttempt] = useState(0);
  const [resetting, setResetting] = useState(false);
  const [loadingData, setLoadingData] = useState(false);
  const restoring = Boolean(savedId && workspace?.id !== savedId && !workspaceError);

  useEffect(() => {
    if (!savedId || workspace?.id === savedId) return;
    const controller = new AbortController();
    openWorkspace(savedId, AbortSignal.any([controller.signal, AbortSignal.timeout(15_000)]))
      .then(next => {
        if (!controller.signal.aborted) setWorkspace(next);
      }, error => {
        if (controller.signal.aborted) return;
        if (error instanceof RequestError && error.status === 404) {
          sessionStorage.removeItem(workspaceKey);
          setSavedId(null);
          setWorkspaceError('Workspace expired or unavailable. Load demo data or upload a CSV to continue.');
        } else {
          setWorkspaceError('Could not reconnect to the workspace.');
        }
      });
    return () => controller.abort();
  }, [savedId, workspace?.id, workspaceAttempt]);

  function useWorkspace(next: Workspace) {
    sessionStorage.setItem(workspaceKey, next.id);
    setSavedId(next.id);
    setWorkspace(next);
    setWorkspaceError('');
  }

  async function resetWorkspace() {
    if (!workspace || !window.confirm('Reset this workspace and clear its data?')) return;
    setResetting(true);
    try {
      await removeWorkspace(workspace.id).catch(error => {
        if (!(error instanceof RequestError && error.status === 404)) throw error;
      });
      sessionStorage.removeItem(workspaceKey);
      setSavedId(null);
      setWorkspace(undefined);
      setWorkspaceError('');
    } catch {
      setWorkspaceError('Could not reset the workspace. Try again.');
    } finally {
      setResetting(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    readStatus(AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]))
      .then(setStatus, () => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [attempt]);

  const links = <nav aria-label="Main navigation">{navigation.map(({path, title, icon: Icon}) =>
    <a key={path} href={path} aria-current={path === page.path ? 'page' : undefined}><Icon size={17} />{title}</a>)}</nav>;
  const brand = <a className="brand" href="/"><span><Layers3 size={20} /></span>StockPilot</a>;
  const connection = error ? 'API unavailable' : status ? 'API connected' : 'Checking API…';

  return <>
    <a className="skip" href="#main">Skip to content</a>
    <aside className="sidebar">{brand}{links}<div className="sidebar-footer">Made by <strong>Aman Kumar IITD</strong></div></aside>
    <dialog ref={drawer} aria-label="Navigation">
      <div className="drawer-top">{brand}<button onClick={() => drawer.current?.close()} aria-label="Close navigation">×</button></div>
      {links}
    </dialog>
    <div className="shell">
      <header className="header">
        <div className="workspace"><button className="menu" onClick={() => drawer.current?.showModal()} aria-label="Open navigation"><Menu size={21} /></button>
          <span>Workspace</span><span className="divider">/</span><strong>{workspace?.source ?? (restoring ? 'Loading data…' : 'No data loaded')}</strong></div>
        <div className="header-actions">{workspace && <button className="reset" disabled={resetting || loadingData} onClick={() => void resetWorkspace()}>{resetting ? 'Resetting…' : 'Reset'}</button>}<div className={`status${error ? " status-error" : status ? " status-connected" : ""}`} role="status"><Circle size={8} fill="currentColor" className={status ? 'online' : ''} />{connection}
          {error && <button onClick={() => { setError(false); setAttempt(attempt + 1); }} aria-label="Retry API check"><RefreshCw size={15} /></button>}
        </div></div>
      </header>
      <main id="main" tabIndex={-1}>
        {workspaceError && <div className="message error" role="alert">{workspaceError} {savedId && !workspace && <button onClick={() => {
          setWorkspaceError('');
          setWorkspaceAttempt(workspaceAttempt + 1);
        }}>Retry</button>}</div>}
        {page.path === '/' ? <Overview key={workspace?.id} workspace={workspace} /> : page.path === '/data' ?
          <Data workspace={workspace} restoring={restoring || resetting} onChange={useWorkspace} onBusy={setLoadingData} /> : page.path === '/forecasts' ?
          <Forecasts key={workspace?.id} workspace={workspace} restoring={restoring} /> :
          page.path === '/replenishment' || page.path === '/scenario-lab' || page.path === '/benchmark' ?
          <InventoryPage key={`${page.path}/${workspace?.id}`} workspace={workspace} restoring={restoring}
            page={page.path === '/replenishment' ? 'plan' : page.path === '/scenario-lab' ? 'scenario' : 'benchmark'} /> : <>
          <div className="heading"><div><h1>{page.title}</h1><p>{page.description}</p></div></div>
          <section className="card detail">
            <span className="tile"><page.icon size={21} /></span>
            {page.path === '/methodology' ? <>
              <h2>System status</h2>
              <p>{status ? `API version ${status.health.version}. ${status.readiness.message}` : connection}</p>
              <h2>Demand and inventory</h2>
              <p>Recorded sales can undercount demand when an item is out of stock. Forecast intervals describe daily uncertainty. Replenishment targets use cumulative demand from seeded paths over lead time plus the review period.</p>
              <h2>Inventory policy</h2>
              <p>Inventory position includes on-hand stock and outstanding inbound. The order-up-to target is the selected quantile of protection-period demand. CP-SAT allocates whole units within budget and receiving limits.</p>
              <h2>Simulation and evidence</h2>
              <p>Each day receives dated orders before serving demand. Comparisons share demand paths and operating assumptions. Simulated outcomes are conditional, and cycle service and fill rate measure different outcomes.</p>
              <p><a className="text-link" href="https://github.com/StarAv18/StockPilot/tree/main/learning">Learning handbook and reproducibility notes</a></p>
            </> : <>
              <h2>Waiting for inputs</h2>
              <p>{page.next}</p>
              <a className="text-link" href="/data">View data setup <ArrowRight size={15} /></a>
            </>}
          </section>
        </>}
        <footer className="workspace-footer">
          <p>Source: {workspace?.source ?? 'none'} <span>·</span> As of: {workspace?.end_date ?? 'unavailable'}</p>
          <p className="creator-credit">Made by <strong>Aman Kumar IITD</strong></p>
        </footer>
      </main>
    </div>
  </>;
}

createRoot(document.getElementById('root')!).render(<App />);
