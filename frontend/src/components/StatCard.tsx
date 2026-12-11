import { LucideIcon } from 'lucide-react'
import Sparkline from './Sparkline'

export interface StatCardProps {
  label: string
  value: number | string
  Icon: LucideIcon
  iconBg: string
  sparkColor: string
  sparkVariant?: 0 | 1 | 2
  sparkDouble?: boolean
  loading?: boolean
}

export default function StatCard({
  label,
  value,
  Icon,
  iconBg,
  sparkColor,
  sparkVariant = 0,
  sparkDouble = false,
  loading = false,
}: StatCardProps) {
  return (
    <div className="flex items-center gap-4 rounded-2xl border border-slate-100 bg-white p-5 shadow-sm">
      <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ${iconBg}`}>
        <Icon style={{ width: 20, height: 20 }} />
      </div>
      <div className="min-w-0">
        <div className="text-sm text-slate-500">{label}</div>
        <div className="text-2xl font-bold text-slate-900">
          {loading ? <span className="inline-block h-7 w-10 animate-pulse rounded bg-slate-100" /> : value}
        </div>
      </div>
      <div className="ml-auto hidden w-28 sm:block">
        <Sparkline color={sparkColor} variant={sparkVariant} double={sparkDouble} />
      </div>
    </div>
  )
}