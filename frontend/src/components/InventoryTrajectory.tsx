import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

export default function InventoryTrajectory({ data }: {
  data: { day: number; current: number; baseline?: number; lost: number }[];
}) {
  return <div role="img" aria-label="Average inventory trajectory">
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={data}>
        <CartesianGrid vertical={false} stroke="#e3e9e6" />
        <XAxis dataKey="day" tickFormatter={day => `Day ${day}`} minTickGap={28} />
        <YAxis width={46} />
        <Tooltip />
        <Legend />
        <Line isAnimationActive={false} type="linear" dataKey="baseline" name="Reference on hand" stroke="#586581" dot={false} />
        <Line isAnimationActive={false} type="linear" dataKey="current" name="On hand" stroke="#087358" dot={false} />
        <Line isAnimationActive={false} type="linear" dataKey="lost" name="Lost units" stroke="#b74f3c" dot={false} />
      </LineChart>
    </ResponsiveContainer>
  </div>;
}
