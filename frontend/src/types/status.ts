export interface Health {
  status: 'ok';
  version: string;
}

export interface Readiness {
  status: 'not_ready';
  forecast_artifacts: 'unavailable';
  message: string;
}
