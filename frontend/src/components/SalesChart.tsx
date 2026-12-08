import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

const axisDate = (timestamp: number) => new Date(timestamp).toISOString().slice(5, 10);

export default function SalesChart({ points, showDots }: {
  points: { day: number; units: number | null }[]; showDots: boolean;
}) {
  const single = points.length === 1 ? points[0].day : null;
  const domain = single === null ? ['dataMin', 'dataMax'] : [single - 86_400_000, single + 86_400_000];
  return (
    <ResponsiveContainer width="100%" height={252} minWidth={0}>
      <LineChart data={points} margin={{ top: 12, right: 18, bottom: 4, left: 4 }}>
        <CartesianGrid vertical={false} stroke="#dde5ed" />
        <XAxis dataKey="day" type="number" scale="time" domain={domain} tickFormatter={axisDate} tick={{fontSize: 11}} minTickGap={24} />
        <YAxis allowDecimals={false} width={40} tick={{fontSize: 11}} />
        <Tooltip labelFormatter={value => new Date(Number(value)).toISOString().slice(0, 10)} />
        <Line name="Units sold" type="linear" dataKey="units" stroke="#087f78" strokeWidth={2}
          dot={showDots} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
