import { Area, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { ForecastPoint, SeriesDetail } from '../types/workspace';

export default function ForecastChart({ history, points, asOf }: {
  history: SeriesDetail['rows'];
  points: ForecastPoint[];
  asOf: string;
}) {
  const byDate = new Map(history.map(row => [row.date, row.units_sold]));
  const lastDay = Date.parse(asOf);
  const dates = Array.from({ length: 28 }, (_, offset) =>
    new Date(lastDay - (27 - offset) * 86_400_000).toISOString().slice(0, 10));
  const chart = [
    ...dates.map(date => ({ date, observed: byDate.get(date) ?? null })),
    ...points.map(point => ({ date: point.date, median: point.p50, interval: [point.p10, point.p90] })),
  ];
  return <div aria-label="Historical sales and forecast chart">
    <ResponsiveContainer width="100%" height={300}>
      <ComposedChart data={chart} margin={{ right: 12, left: 0 }}>
        <CartesianGrid vertical={false} stroke="#e3e9e6" />
        <XAxis dataKey="date" tickFormatter={value => String(value).slice(5)} minTickGap={28} />
        <YAxis width={45} allowDecimals={false} />
        <Tooltip />
        <Legend />
        <ReferenceLine x={asOf} stroke="#65756f" strokeDasharray="4 4" />
        <Area isAnimationActive={false} type="linear" dataKey="interval" name="P10–P90" stroke="none" fill="#addccb" />
        <Line isAnimationActive={false} type="linear" dataKey="observed" name="Historical sales" stroke="#526785" dot={false} />
        <Line isAnimationActive={false} type="linear" dataKey="median" name="P50" stroke="#087358" strokeWidth={2} dot={false} />
      </ComposedChart>
    </ResponsiveContainer>
  </div>;
}
