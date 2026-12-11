import type { RiskBucket } from '../../types'

export const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: '#ef4444',
  HIGH: '#f59e0b',
  MEDIUM: '#3b82f6',
  LOW: '#22c55e',
}

const R = 54
const CIRCUMFERENCE = 2 * Math.PI * R

export default function SeverityDonut({
  buckets,
  filter,
}: {
  buckets: RiskBucket[]
  filter: string // 'All' | 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW'
}) {
  const counts: Record<string, number> = { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 }
  buckets.forEach((b) => {
    if (b.label in counts) counts[b.label] = b.count
  })
  const total = counts.CRITICAL + counts.HIGH + counts.MEDIUM + counts.LOW

  // Arc = share of the selected severity (full ring for "All").
  // When the workspace has no risks yet, the small arc is DECORATIVE styling
  // matching the design mock — the counts beside it remain the real data.
  let fraction = 0
  if (total > 0) {
    fraction = filter === 'All' ? 1 : (counts[filter] ?? 0) / total
  }
  const decorative = total === 0
  const dash = decorative
    ? `${0.12 * CIRCUMFERENCE} ${CIRCUMFERENCE}`
    : `${fraction * CIRCUMFERENCE} ${CIRCUMFERENCE}`

  return (
    <div className="relative h-44 w-44 shrink-0">
      <svg viewBox="0 0 140 140" className="h-full w-full -rotate-90">
        <circle cx="70" cy="70" r={R} fill="none" stroke="#ecedf3" strokeWidth="13" />
        <circle
          cx="70"
          cy="70"
          r={R}
          fill="none"
          stroke={decorative ? '#a5b4fc' : '#6366f1'}
          strokeWidth="13"
          strokeLinecap="round"
          strokeDasharray={dash}
          opacity={decorative ? 0.45 : 1}
          className="transition-all duration-500"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <div className="text-3xl font-bold text-slate-900">{total}</div>
        <div className="text-xs text-slate-400">Total Risks</div>
      </div>
    </div>
  )
}