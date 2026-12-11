import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Users,
  FileText,
  Building2,
  LayoutGrid,
  Share2,
  TrendingUp,
  Plus,
  BarChart3,
  LayoutGrid as GridIcon,
  Lightbulb,
  Zap,
  History,
  RefreshCw,
  ArrowRight,
} from 'lucide-react'
import Card from '../components/Card'
import StatCard from '../components/StatCard'
import SegmentedControl from '../components/SegmentedControl'
import PageHeader from '../components/PageHeader'
import EmptyChart from '../components/EmptyChart'
import SeverityDonut, { SEVERITY_COLORS } from '../components/charts/SeverityDonut'
import { useAsync } from '../hooks/useAsync'
import { touchLastUpdated } from '../hooks/useLastUpdated'
import { api } from '../services/api'
import type { RiskBucket } from '../types'
import { formatDateTime } from '../utils/format'

type SeverityFilter = 'All' | 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW'

const LEGEND_ROWS: { key: string; label: string }[] = [
  { key: 'CRITICAL', label: 'Critical' },
  { key: 'HIGH', label: 'High' },
  { key: 'MEDIUM', label: 'Medium' },
  { key: 'LOW', label: 'Low' },
]

export default function OverviewPage() {
  const navigate = useNavigate()
  const summary = useAsync(() => api.getSummary(), [])
  const distribution = useAsync(() => api.getRiskDistribution(), [])
  const concentration = useAsync(() => api.getConcentration(), [])
  const docs = useAsync(() => api.listDocuments().catch(() => []), [])

  const [severityFilter, setSeverityFilter] = useState<SeverityFilter>('All')
  const [busy, setBusy] = useState<string | null>(null)
  const [actionMsg, setActionMsg] = useState<string | null>(null)

  useEffect(() => {
    if (summary.data) touchLastUpdated()
  }, [summary.data])

  const counts: Record<string, number> = { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 }
  distribution.data?.by_severity.forEach((b) => {
    if (b.label in counts) counts[b.label] = b.count
  })
  const totalRisks = counts.CRITICAL + counts.HIGH + counts.MEDIUM + counts.LOW

  const stats = summary.data
    ? [
        { label: 'People', value: summary.data.people, Icon: Users, iconBg: 'bg-violet-100 text-violet-600', sparkColor: '#8b5cf6', sparkVariant: 0 as const, sparkDouble: false },
        { label: 'Projects', value: summary.data.projects, Icon: FileText, iconBg: 'bg-blue-100 text-blue-600', sparkColor: '#3b82f6', sparkVariant: 1 as const, sparkDouble: true },
        { label: 'Clients', value: summary.data.clients, Icon: Building2, iconBg: 'bg-emerald-100 text-emerald-600', sparkColor: '#10b981', sparkVariant: 2 as const, sparkDouble: false },
        { label: 'Systems', value: summary.data.systems, Icon: LayoutGrid, iconBg: 'bg-orange-100 text-orange-500', sparkColor: '#f97316', sparkVariant: 0 as const, sparkDouble: true },
        { label: 'Documents', value: summary.data.documents, Icon: FileText, iconBg: 'bg-amber-100 text-amber-500', sparkColor: '#f59e0b', sparkVariant: 1 as const, sparkDouble: false },
        { label: 'Relationships', value: summary.data.relationships, Icon: Share2, iconBg: 'bg-blue-100 text-blue-600', sparkColor: '#3b82f6', sparkVariant: 2 as const, sparkDouble: true },
        { label: 'Risks', value: summary.data.risks, Icon: TrendingUp, iconBg: 'bg-violet-100 text-violet-600', sparkColor: '#8b5cf6', sparkVariant: 0 as const, sparkDouble: false },
      ]
    : []

  const loadingStats = summary.loading && !summary.data

  const runAction = async (name: string, fn: () => Promise<string>) => {
    setBusy(name)
    setActionMsg(null)
    try {
      setActionMsg(await fn())
    } catch (err) {
      setActionMsg(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(null)
    }
  }

  const onRecalculate = () =>
    runAction('recalc', async () => {
      const r = await api.recalculateRisks()
      distribution.reload()
      summary.reload()
      concentration.reload()
      return `Recalculated — ${r.created} created, ${r.updated} updated, ${r.removed} removed.`
    })

  const onSeed = () =>
    runAction('seed', async () => {
      if (!confirm('Reset and seed the demo workspace?')) return 'Cancelled.'
      const res = await fetch('/api/demo/seed?force=true', { method: 'POST' })
      const body = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(body.detail || `HTTP ${res.status}`)
      summary.reload()
      distribution.reload()
      concentration.reload()
      docs.reload()
      return `Seeded: ${body.people} people, ${body.relationships} relationships, ${body.risks_detected} risks.`
    })

  const topConcentration = concentration.data?.slice(0, 3) ?? []
  const maxCritical = Math.max(1, ...topConcentration.map((r) => r.total_critical))

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Dashboard"
        title="Overview"
        subtitle="Your XATU workspace at a glance."
      />

      {/* Stat cards */}
      {summary.error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {summary.error.message} —{' '}
          <button onClick={summary.reload} className="font-medium underline">
            retry
          </button>
        </div>
      )}
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        {loadingStats &&
          Array.from({ length: 7 }).map((_, i) => (
            <div key={i} className="h-[104px] animate-pulse rounded-2xl border border-slate-100 bg-white" />
          ))}
        {stats.map((s) => (
          <StatCard key={s.label} {...s} loading={false} />
        ))}
        <Link
          to="/graph"
          className="flex items-center justify-center gap-3 rounded-2xl border border-slate-100 bg-white p-5 shadow-sm transition hover:shadow-md"
        >
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-600">
            <Plus style={{ width: 18, height: 18 }} />
          </span>
          <span className="text-sm font-semibold text-slate-800">View Details</span>
        </Link>
      </div>

      {/* Risk distribution + category */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.15fr_1fr]">
        <Card
          title="Risk distribution"
          subtitle="Detected risks by severity"
          icon={<BarChart3 style={{ width: 16, height: 16 }} />}
          actions={
            <SegmentedControl<SeverityFilter>
              options={[
                { value: 'All', label: 'All' },
                { value: 'LOW', label: 'Low' },
                { value: 'MEDIUM', label: 'Medium' },
                { value: 'HIGH', label: 'High' },
              ]}
              value={severityFilter}
              onChange={setSeverityFilter}
            />
          }
        >
          {distribution.error && (
            <div className="text-xs text-rose-600">Failed to load risk data.</div>
          )}
          {distribution.loading && !distribution.data && (
            <div className="h-44 animate-pulse rounded-xl bg-slate-50" />
          )}
          {distribution.data && (
            <div className="flex flex-wrap items-center gap-x-8 gap-y-6">
              <SeverityDonut buckets={distribution.data.by_severity} filter={severityFilter} />

              {/* Legend — fixed width, can never collide with the bars */}
              <div className="w-[190px] shrink-0 space-y-3">
                {LEGEND_ROWS.filter(
                  (r) => severityFilter === 'All' || r.key === severityFilter,
                ).map((row) => (
                  <div key={row.key} className="flex items-center gap-2.5 text-sm">
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{ background: SEVERITY_COLORS[row.key] }}
                    />
                    <span className="text-slate-600">{row.label}</span>
                    <span className="ml-auto font-semibold text-slate-900">
                      {counts[row.key]}
                    </span>
                  </div>
                ))}
              </div>

              {/* Bars — own wrapping block with a guaranteed min height */}
              <div className="min-w-[220px] flex-1 self-stretch">
                {totalRisks > 0 ? (
                  <div className="flex h-full min-h-[150px] items-end justify-center gap-8 border-t border-slate-100 pt-4 sm:border-t-0 sm:pt-0">
                    {LEGEND_ROWS.map((row) => {
                      const max = Math.max(1, ...LEGEND_ROWS.map((r) => counts[r.key]))
                      const h = 16 + (counts[row.key] / max) * 88
                      return (
                        <div key={row.key} className="flex flex-col items-center gap-1.5">
                          <div
                            className="w-8 rounded-md transition-all"
                            style={{
                              height: h,
                              background: SEVERITY_COLORS[row.key],
                              opacity: counts[row.key] > 0 ? 0.85 : 0.25,
                            }}
                          />
                          <span className="text-[10px] font-medium text-slate-500">
                            {counts[row.key]}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                ) : (
                  <EmptyChart variant="bars" />
                )}
              </div>
            </div>
          )}
        </Card>

        <Card
          title="Risks by category"
          subtitle="Breakdown of detected risk types"
          icon={<GridIcon style={{ width: 16, height: 16 }} />}
          actions={
            <Link to="/risks" className="flex items-center gap-1 text-sm font-medium text-indigo-600 hover:text-indigo-700">
              View all <ArrowRight style={{ width: 14, height: 14 }} />
            </Link>
          }
        >
          {distribution.loading && !distribution.data && (
            <div className="h-44 animate-pulse rounded-xl bg-slate-50" />
          )}
          {distribution.data &&
            (distribution.data.by_type.length === 0 ? (
              <EmptyChart variant="pie" />
            ) : (
              <div className="space-y-3 pt-1">
                {distribution.data.by_type.slice(0, 5).map((b: RiskBucket) => {
                  const max = Math.max(...distribution.data!.by_type.map((x) => x.count))
                  return (
                    <div key={b.label}>
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <span className="font-medium text-slate-700">
                          {b.label
                            .replace(/_/g, ' ')
                            .toLowerCase()
                            .replace(/\b\w/g, (c: string) => c.toUpperCase())}
                        </span>
                        <span className="font-semibold text-slate-900">{b.count}</span>
                      </div>
                      <div className="h-2 rounded-full bg-slate-100">
                        <div
                          className="h-2 rounded-full bg-gradient-to-r from-indigo-500 to-violet-500"
                          style={{ width: `${(b.count / max) * 100}%` }}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            ))}
        </Card>
      </div>

      {/* Knowledge concentration */}
      <Card
        title="Knowledge concentration"
        subtitle="People connected to the most critical systems and processes (knowledge concentration, not performance)."
        icon={<Lightbulb style={{ width: 16, height: 16 }} />}
        className="relative overflow-hidden"
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-20 -right-10 h-64 w-[420px] rounded-full bg-gradient-to-tr from-indigo-200/50 via-violet-100/40 to-transparent blur-2xl"
        />
        <div className="relative">
          {concentration.error && (
            <div className="text-xs text-rose-600">Failed to load concentration data.</div>
          )}
          {concentration.loading && !concentration.data && (
            <div className="h-32 animate-pulse rounded-xl bg-slate-50" />
          )}
          {concentration.data && (
            <div className="grid grid-cols-1 gap-8 lg:grid-cols-[1fr_320px]">
              {topConcentration.length === 0 ? (
                <>
                  <div className="space-y-5">
                    {[100, 80, 62].map((w, i) => (
                      <div key={i} className="flex items-center gap-4">
                        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-400">
                          {i + 1}
                        </span>
                        <div className="h-2.5 rounded-full bg-slate-100" style={{ width: `${w}%` }} />
                        <span className="ml-auto text-sm text-slate-300">—</span>
                      </div>
                    ))}
                  </div>
                  <div className="flex items-center justify-center text-xs text-slate-400">
                    No critical knowledge concentration detected yet.
                  </div>
                </>
              ) : (
                <>
                  <div className="space-y-5">
                    {topConcentration.map((row, i) => (
                      <div key={row.person_id} className="flex items-center gap-4">
                        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-50 text-xs font-bold text-indigo-600">
                          {i + 1}
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="mb-1 flex items-center justify-between">
                            <span className="truncate text-sm font-semibold text-slate-800">
                              {row.person_name}
                            </span>
                            <span className="ml-3 shrink-0 text-xs text-slate-500">
                              {row.critical_systems} systems · {row.critical_processes} processes
                            </span>
                          </div>
                          <div className="h-2 rounded-full bg-slate-100">
                            <div
                              className="h-2 rounded-full bg-gradient-to-r from-indigo-500 to-violet-500"
                              style={{ width: `${(row.total_critical / maxCritical) * 100}%` }}
                            />
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="hidden items-center justify-end lg:flex">
                    <Link
                      to="/graph"
                      className="flex items-center gap-1 text-sm font-medium text-indigo-600 hover:text-indigo-700"
                    >
                      Open graph <ArrowRight style={{ width: 14, height: 14 }} />
                    </Link>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </Card>

      {/* Quick actions + recent documents */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card
          title="Quick actions"
          icon={<Zap style={{ width: 16, height: 16 }} />}
          actions={
            <Link to="/risks" className="flex items-center gap-1 text-sm font-medium text-indigo-600 hover:text-indigo-700">
              View all <ArrowRight style={{ width: 14, height: 14 }} />
            </Link>
          }
        >
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => navigate('/documents')}
              className="rounded-xl border border-slate-100 bg-slate-50/60 px-4 py-3 text-left text-sm font-medium text-slate-700 transition hover:bg-slate-100"
            >
              Upload documents
            </button>
            <button
              type="button"
              disabled={busy === 'recalc'}
              onClick={onRecalculate}
              className="rounded-xl border border-slate-100 bg-slate-50/60 px-4 py-3 text-left text-sm font-medium text-slate-700 transition hover:bg-slate-100 disabled:opacity-50"
            >
              {busy === 'recalc' ? 'Recalculating…' : 'Recalculate risks'}
            </button>
            <button
              type="button"
              disabled={busy === 'seed'}
              onClick={onSeed}
              className="rounded-xl border border-slate-100 bg-slate-50/60 px-4 py-3 text-left text-sm font-medium text-slate-700 transition hover:bg-slate-100 disabled:opacity-50"
            >
              {busy === 'seed' ? 'Seeding…' : 'Seed demo data'}
            </button>
            <button
              type="button"
              onClick={() => navigate('/ask')}
              className="rounded-xl border border-slate-100 bg-slate-50/60 px-4 py-3 text-left text-sm font-medium text-slate-700 transition hover:bg-slate-100"
            >
              Ask XATU
            </button>
          </div>
          {actionMsg && (
            <div className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
              {actionMsg}
            </div>
          )}
        </Card>

        <Card
          title="Recent documents"
          icon={<History style={{ width: 16, height: 16 }} />}
          actions={
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={docs.reload}
                title="Refresh"
                className="text-slate-400 transition hover:text-slate-600"
              >
                <RefreshCw style={{ width: 15, height: 15 }} />
              </button>
              <Link to="/documents" className="flex items-center gap-1 text-sm font-medium text-indigo-600 hover:text-indigo-700">
                Manage <ArrowRight style={{ width: 14, height: 14 }} />
              </Link>
            </div>
          }
        >
          {docs.loading && !docs.data && (
            <div className="h-28 animate-pulse rounded-xl bg-slate-50" />
          )}
          {docs.data && docs.data.length === 0 && (
            <div className="py-6 text-center text-xs text-slate-400">
              No documents yet. Upload one to start building the graph.
            </div>
          )}
          {docs.data && docs.data.length > 0 && (
            <ul className="divide-y divide-slate-50">
              {docs.data.slice(0, 4).map((doc) => (
                <li key={doc.id} className="flex items-center gap-3 py-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-blue-500">
                    <FileText style={{ width: 14, height: 14 }} />
                  </span>
                  <div className="min-w-0">
                    <div className="truncate text-sm font-medium text-slate-800">{doc.filename}</div>
                    <div className="text-[11px] text-slate-400">
                      {formatDateTime(doc.upload_date)}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  )
}