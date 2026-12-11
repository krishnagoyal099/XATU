import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ConcentrationRow } from '../../types'

export default function ConcentrationChart({ data }: { data: ConcentrationRow[] }) {
  if (!data.length) {
    return (
      <div className="text-xs text-slate-500 py-8 text-center">
        No critical knowledge concentration detected yet.
      </div>
    )
  }
  return (
    <div style={{ width: '100%', height: 280 }}>
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="person_name" tick={{ fontSize: 12 }} />
          <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
          <Tooltip />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Bar dataKey="critical_systems" name="Critical systems" fill="#f97316" stackId="a" />
          <Bar dataKey="critical_processes" name="Critical processes" fill="#06b6d4" stackId="a" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}