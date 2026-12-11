import {
  LayoutDashboard,
  Waypoints,
  MessageSquare,
  ShieldCheck,
  FileText,
  Settings,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { useLastUpdated } from '../hooks/useLastUpdated'
import { timeAgo } from '../utils/format'

const navItems = [
  { to: '/overview', label: 'Overview', Icon: LayoutDashboard },
  { to: '/graph', label: 'Knowledge Graph', Icon: Waypoints },
  { to: '/ask', label: 'Ask XATU', Icon: MessageSquare },
  { to: '/risks', label: 'Knowledge Risks', Icon: ShieldCheck },
  { to: '/documents', label: 'Documents', Icon: FileText },
  { to: '/settings', label: 'Settings', Icon: Settings },
]

export default function Sidebar() {
  const lastUpdated = useLastUpdated()

  return (
    <aside className="z-10 flex w-[270px] shrink-0 flex-col border-r border-slate-100 bg-[#f7f7fb]">
      {/* Logo */}
      <div className="flex items-center gap-3 px-5 pb-5 pt-6">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-500 text-lg font-extrabold text-white shadow-md shadow-indigo-200">
          X
        </div>
        <div>
          <div className="text-[15px] font-bold text-slate-900">XATU</div>
          <div className="text-[11px] text-slate-400">Knowledge. Made Intelligent.</div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 space-y-1 px-3 pt-2">
        {navItems.map(({ to, label, Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-2xl px-4 py-2.5 text-sm transition-colors ${
                isActive
                  ? 'bg-indigo-100/80 font-semibold text-indigo-700'
                  : 'font-medium text-slate-600 hover:bg-slate-100/80 hover:text-slate-900'
              }`
            }
          >
            <Icon style={{ width: 18, height: 18 }} className="shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Status footer */}
      <div className="px-3 pb-5">
        <div className="rounded-2xl border border-slate-100 bg-white px-4 py-3 shadow-sm">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
            </span>
            System Online
          </div>
          <div className="mt-1 text-[11px] text-slate-400">
            Last updated: {timeAgo(lastUpdated)}
          </div>
        </div>
      </div>
    </aside>
  )
}