import { ReactNode } from 'react'

export default function EmptyState({
  title,
  detail,
  action,
}: {
  title: string
  detail?: string
  action?: ReactNode
}) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50/60 px-6 py-8 text-center">
      <div className="text-sm font-medium text-slate-700">{title}</div>
      {detail && <div className="mt-1 text-xs text-slate-500">{detail}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}