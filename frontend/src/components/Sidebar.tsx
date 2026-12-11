import {
  LayoutDashboard,
  Network,
  MessageSquare,
  ShieldAlert,
  FileText,
  Settings,
  BrainCircuit,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'

const navItems = [
  { to: '/overview', label: 'Overview', Icon: LayoutDashboard },
  { to: '/graph', label: 'Knowledge Graph', Icon: Network },
  { to: '/ask', label: 'Ask KnowBefore', Icon: MessageSquare },
  { to: '/risks', label: 'Knowledge Risks', Icon: ShieldAlert },
  { to: '/documents', label: 'Documents', Icon: FileText },
  { to: '/settings', label: 'Settings', Icon: Settings },
]

export default function Sidebar() {
  return (
    <aside className="w-64 shrink-0 bg-slate-900 text-slate-200 flex flex-col">
      <div className="px-5 py-6 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-blue-500 to-violet-500 flex items-center justify-center">
            <BrainCircuit className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white">KnowBefore</div>
            <div className="text-xs text-slate-400">Knowledge Risk Intelligence</div>
          </div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1">
        {navItems.map(({ to, label, Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                isActive
                  ? 'bg-slate-800 text-white'
                  : 'text-slate-300 hover:bg-slate-800/60 hover:text-white'
              }`
            }
          >
            <Icon className="h-4 w-4" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="px-5 py-4 border-t border-slate-800 text-xs text-slate-500">
        <div>KnowBefore v0.7.0</div>
        <div>Authentication-free demo workspace</div>
      </div>
    </aside>
  )
}