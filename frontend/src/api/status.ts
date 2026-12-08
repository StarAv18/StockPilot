import type { Health, Readiness } from '../types/status';

export async function readStatus(signal: AbortSignal) {
  const options = { signal, headers: { Accept: 'application/json' } };
  const [live, ready] = await Promise.all([
    fetch('/api/v1/health', options),
    fetch('/api/v1/ready', options),
  ]);
  if (!live.ok || (!ready.ok && ready.status !== 503)) {
    throw new Error('The status check could not complete.');
  }
  const health: Health = await live.json();
  const readiness: Readiness = await ready.json();
  if (health.status !== 'ok' || typeof health.version !== 'string' ||
      (ready.ok ? readiness.status !== 'ready' || readiness.forecast_artifacts !== 'available' :
        readiness.status !== 'not_ready' || readiness.forecast_artifacts !== 'unavailable') ||
      typeof readiness.message !== 'string') {
    throw new Error('The service returned an invalid status.');
  }
  return { health, readiness };
}
