import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { RiskBucket } from '../../types'
import { humanizeType } from '../../utils/format'

export default function RiskCategoryChart({ data }: { data: RiskBucket[] }) {
  if (!data.length) {
    return <div className="text-xs text-slate-500 py-8 text-center">No risk data yet.</div>
  }
  const chartData = data.map((b) => ({ ...b, humanLabel: humanizeType(b.label) }))
  return (
    <div style={{ width: '100%', height: 240 }}>
      <ResponsiveContainer>
        <BarChart
          data={chartData}
          layout="vertical"
          margin={{ top: 8, right: 12, left: 8, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
          <YAxis
            type="category"
            dataKey="humanLabel"
            width={160}
            tick={{ fontSize: 11 }}
          />
          <Tooltip />
          <Bar dataKey="count" fill="#8b5cf6" radius={[0, 4, 4, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}