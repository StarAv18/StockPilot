export interface Health {
  status: 'ok';
  version: string;
}

export interface Readiness {
  status: 'not_ready' | 'ready';
  forecast_artifacts: 'unavailable' | 'available';
  message: string;
}
