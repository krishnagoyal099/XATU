import { ReactNode } from 'react'

interface CardProps {
  title?: string
  subtitle?: string
  icon?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
  bodyClassName?: string
}

export default function Card({
  title,
  subtitle,
  icon,
  actions,
  children,
  className = '',
  bodyClassName = '',
}: CardProps) {
  return (
    <section
      className={`rounded-2xl border border-slate-100 bg-white shadow-sm ${className}`}
    >
      {(title || actions) && (
        <div className="flex items-start justify-between gap-4 px-5 pb-3 pt-5">
          <div className="flex items-start gap-3">
            {icon && (
              <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-slate-500">
                {icon}
              </div>
            )}
            <div>
              {title && <h2 className="text-[15px] font-bold text-slate-900">{title}</h2>}
              {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
            </div>
          </div>
          {actions}
        </div>
      )}
      <div className={`px-5 pb-5 ${bodyClassName}`}>{children}</div>
    </section>
  )
}