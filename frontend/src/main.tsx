import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ArrowRight, Circle, Layers3, Menu, RefreshCw } from 'lucide-react';
import '@fontsource-variable/inter';
import './style.css';
import { readStatus } from './api/status';
import { navigation } from './components/navigation';
import { Overview } from './pages/Overview';

function App() {
  const path = location.pathname.replace(/\/$/, '') || '/';
  const page = navigation.find((entry) => entry.path === path) ?? navigation[0];
  const drawer = useRef<HTMLDialogElement>(null);
  const [attempt, setAttempt] = useState(0);
  const [status, setStatus] = useState<Awaited<ReturnType<typeof readStatus>>>();
  const [error, setError] = useState(false);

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
    <aside className="sidebar">{brand}{links}<div className="sidebar-footer">Predict demand.<br />Quantify risk.<br />Optimise inventory.</div></aside>
    <dialog ref={drawer} aria-label="Navigation">
      <div className="drawer-top">{brand}<button onClick={() => drawer.current?.close()} aria-label="Close navigation">×</button></div>
      {links}
    </dialog>
    <div className="shell">
      <header className="header">
        <div className="workspace"><button className="menu" onClick={() => drawer.current?.showModal()} aria-label="Open navigation"><Menu size={21} /></button>
          <span>Workspace</span><span className="divider">/</span><strong>No data loaded</strong></div>
        <div className="status" role="status"><Circle size={8} fill="currentColor" className={status ? 'online' : ''} />{connection}
          {error && <button onClick={() => { setError(false); setAttempt(attempt + 1); }} aria-label="Retry API check"><RefreshCw size={15} /></button>}
        </div>
      </header>
      <main id="main" tabIndex={-1}>
        {page.path === '/' ? <Overview /> : <>
          <div className="heading"><div><h1>{page.title}</h1><p>{page.description}</p></div></div>
          <section className="card detail">
            <span className="tile"><page.icon size={21} /></span>
            {page.path === '/methodology' ? <>
              <h2>System status</h2>
              <p>{status ? `API version ${status.health.version}. ${status.readiness.message}` : connection}</p>
              <h2>Demand and inventory</h2>
              <p>Recorded sales can undercount demand when an item is out of stock. Forecast intervals describe daily uncertainty. Replenishment decisions require cumulative demand over lead time and the review period.</p>
            </> : <>
              <h2>{page.path === '/data' ? 'Data setup' : 'Waiting for inputs'}</h2>
              <p>{page.next}</p>
              <a className="text-link" href={page.path === '/data' ? '/methodology' : '/data'}>{page.path === '/data' ? 'View methodology' : 'View data setup'} <ArrowRight size={15} /></a>
            </>}
          </section>
        </>}
        <footer>Source: none <span>·</span> As of: unavailable</footer>
      </main>
    </div>
  </>;
}

createRoot(document.getElementById('root')!).render(<App />);
