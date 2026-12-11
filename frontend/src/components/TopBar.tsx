import { Link } from 'react-router-dom'
import { Search, Bell } from 'lucide-react'

export default function TopBar() {
  return (
    <div className="flex items-center gap-3">
      <Link
        to="/graph"
        title="Search the graph"
        className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-slate-500 shadow-sm ring-1 ring-slate-100 transition hover:text-slate-700"
      >
        <Search className="h-4.5 w-4.5" style={{ width: 18, height: 18 }} />
      </Link>
      <Link
        to="/risks"
        title="Knowledge risks"
        className="relative flex h-10 w-10 items-center justify-center rounded-full bg-white text-slate-500 shadow-sm ring-1 ring-slate-100 transition hover:text-slate-700"
      >
        <Bell style={{ width: 18, height: 18 }} />
        <span className="absolute right-2.5 top-2.5 h-2 w-2 rounded-full bg-rose-500 ring-2 ring-white" />
      </Link>
      <div
        title="Demo workspace (no authentication)"
        className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-xs font-bold text-white shadow-sm"
      >
        KB
      </div>
    </div>
  )
}