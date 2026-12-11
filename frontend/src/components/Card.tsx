import { ReactNode } from 'react'

interface CardProps {
  title?: string
  subtitle?: string
  actions?: ReactNode
  children: ReactNode
  className?: string
}

export default function Card({
  title,
  subtitle,
  actions,
  children,
  className = '',
}: CardProps) {
  return (
    <section
      className={`bg-white rounded-xl border border-slate-200 shadow-sm ${className}`}
    >
      {(title || actions) && (
        <header className="flex items-start justify-between px-5 pt-5 pb-3">
          <div>
            {title && (
              <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
            )}
            {subtitle && (
              <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>
            )}
          </div>
          {actions}
        </header>
      )}
      <div className="px-5 pb-5">{children}</div>
    </section>
  )
}