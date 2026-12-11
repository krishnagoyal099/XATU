import { Outlet } from 'react-router-dom'
import Sidebar from '../components/Sidebar'
import TopBar from '../components/TopBar'

export default function AppLayout() {
  return (
    <div className="relative flex min-h-screen overflow-hidden bg-[#fafafc]">
      {/* Decorative background blobs */}
      <div className="kb-blob -bottom-48 -left-40 h-[480px] w-[480px] bg-gradient-to-tr from-indigo-200/60 via-violet-100/40 to-transparent" />
      <div className="kb-blob -right-40 -top-48 h-[420px] w-[420px] bg-gradient-to-bl from-violet-100/50 via-indigo-100/30 to-transparent" />

      <Sidebar />

      <main className="relative z-10 min-w-0 flex-1 px-8 py-6 lg:px-10">
        <div className="absolute right-8 top-6 z-20 lg:right-10">
          <TopBar />
        </div>
        <Outlet />
      </main>
    </div>
  )
}