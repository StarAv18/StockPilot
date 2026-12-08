import { afterEach, describe, expect, it, vi } from 'vitest';
import { readStatus } from '../src/api/status';

afterEach(() => vi.unstubAllGlobals());

const signal = new AbortController().signal;
const health = () => Response.json({ status: 'ok', version: '0.1.0' });
const readiness = () => Response.json({
  status: 'not_ready', forecast_artifacts: 'unavailable', message: 'Artifacts pending.',
}, { status: 503 });

describe('live status client', () => {
  it('uses the versioned endpoints and accepts artifact unavailability', async () => {
    const fetch = vi.fn().mockResolvedValueOnce(health()).mockResolvedValueOnce(readiness());
    vi.stubGlobal('fetch', fetch);
    const result = await readStatus(signal);
    expect(result.health.version).toBe('0.1.0');
    expect(result.readiness.forecast_artifacts).toBe('unavailable');
    expect(fetch.mock.calls.map(([path]) => path)).toEqual(['/api/v1/health', '/api/v1/ready']);
  });

  it('rejects a failed liveness check', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(new Response(null, { status: 500 }))
      .mockResolvedValueOnce(readiness()));
    await expect(readStatus(signal)).rejects.toThrow('could not complete');
  });

  it('rejects an invalid response payload', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(Response.json({ status: 'ok' }))
      .mockResolvedValueOnce(readiness()));
    await expect(readStatus(signal)).rejects.toThrow('invalid status');
  });
});
