export default function EmptyChart({
  variant,
  text = 'No risk data yet.',
}: {
  variant: 'bars' | 'pie'
  text?: string
}) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 py-6">
      {variant === 'bars' ? (
        <div className="flex items-end gap-1.5" aria-hidden="true">
          <div className="h-5 w-3.5 rounded-md bg-slate-200" />
          <div className="h-9 w-3.5 rounded-md bg-slate-300/80" />
          <div className="h-7 w-3.5 rounded-md bg-slate-200" />
        </div>
      ) : (
        <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">
          <circle cx="17" cy="17" r="14" fill="#e2e8f0" />
          <path d="M17 17 L17 3 A14 14 0 0 1 29.5 21 Z" fill="#cbd5e1" />
        </svg>
      )}
      <div className="text-xs text-slate-400">{text}</div>
    </div>
  )
}