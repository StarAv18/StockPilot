import { Activity, Boxes, ChartNoAxesCombined, Database, FlaskConical, LibraryBig, PanelsTopLeft } from 'lucide-react';

export const navigation = [
  { path: '/', title: 'Overview', icon: PanelsTopLeft },
  { path: '/data', title: 'Data', icon: Database, description: 'Review historical sales, dataset quality and operating inputs.', next: 'Demo data and CSV validation are scheduled for the data milestone.' },
  { path: '/forecasts', title: 'Forecasts', icon: ChartNoAxesCombined, description: 'Explore daily demand forecasts and their uncertainty.', next: 'Forecasts and held-out evaluation require the offline forecasting artifacts.' },
  { path: '/replenishment', title: 'Replenishment', icon: Boxes, description: 'Review order recommendations against budget and receiving limits.', next: 'Purchase recommendations require a forecast and operational inputs.' },
  { path: '/scenario-lab', title: 'Scenario Lab', icon: FlaskConical, description: 'Explore the effect of demand changes and supply delays.', next: 'Scenario runs require the inventory simulator.' },
  { path: '/benchmark', title: 'Benchmark', icon: Activity, description: 'Compare inventory policies under the same assumptions.', next: 'Policy comparisons require the simulation engine and baseline policy.' },
  { path: '/methodology', title: 'Methodology', icon: LibraryBig, description: 'Read the model assumptions and understand what the workspace can report.' },
];
