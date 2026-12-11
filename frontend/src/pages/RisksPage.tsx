import { useMemo, useState } from 'react'
import { RefreshCcw } from 'lucide-react'
import Card from '../components/Card'
import Spinner from '../components/Spinner'
import ErrorState from '../components/ErrorState'
import EmptyState from '../components/EmptyState'
import SeverityBadge from '../components/SeverityBadge'
import Badge from '../components/Badge'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import type { RiskStatus, RiskSummary } from '../types'
import { formatDateTime, humanizeType, percent } from '../utils/format'

const SEVERITIES = ['', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] as const
const STATUSES = ['', 'OPEN', 'IN_PROGRESS', 'RESOLVED', 'ACCEPTED'] as const
const STATUS_TONES: Record<string, 'slate' | 'blue' | 'green' | 'yellow'> = {
  OPEN: 'yellow',
  IN_PROGRESS: 'blue',
  RESOLVED: 'green',
  ACCEPTED: 'slate',
}
const NEXT_STATUS: Record<string, RiskStatus[]> = {
  OPEN: ['IN_PROGRESS', 'RESOLVED', 'ACCEPTED'],
  IN_PROGRESS: ['RESOLVED', 'ACCEPTED', 'OPEN'],
  RESOLVED: ['OPEN', 'ACCEPTED'],
  ACCEPTED: ['OPEN', 'RESOLVED'],
}

export default function RisksPage() {
  const [severity, setSeverity] = useState<string>('')
  const [status, setStatus] = useState<string>('')
  const [recalculating, setRecalculating] = useState(false)
  const [recalcSummary, setRecalcSummary] = useState<string | null>(null)

  const list = useAsync(() => api.listRisks({ severity: severity || undefined, status: status || undefined }), [severity, status])

  const stats = useMemo(() => {
    const counts: Record<string, number> = {}
    list.data?.forEach((r) => {
      counts[r.severity] = (counts[r.severity] ?? 0) + 1
    })
    return counts
  }, [list.data])

  const onRecalculate = async () => {
    setRecalculating(true)
    setRecalcSummary(null)
    try {
      const res = await api.recalculateRisks()
      setRecalcSummary(
        `Recalculated — ${res.created} created, ${res.updated} updated, ${res.removed} removed (total ${res.total_detected})`,
      )
      list.reload()
    } catch (err) {
      setRecalcSummary(err instanceof Error ? err.message : String(err))
    } finally {
      setRecalculating(false)
    }
  }

  const onStatusChange = async (risk: RiskSummary, newStatus: RiskStatus) => {
    try {
      await api.updateRiskStatus(risk.id, newStatus)
      list.reload()
    } catch (err) {
      setRecalcSummary(err instanceof Error ? err.message : String(err))
    }
  }

  return (
    <div className="space-y-4">
      <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Knowledge Risks</h1>
          <p className="text-sm text-slate-500 mt-1">
            Deterministic, evidence-backed risk detection from the current graph.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="py-2 px-3 text-sm rounded-lg border border-slate-200 bg-white"
          >
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {s || 'All severities'}
              </option>
            ))}
          </select>
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="py-2 px-3 text-sm rounded-lg border border-slate-200 bg-white"
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s || 'All statuses'}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={recalculating}
            onClick={() => void onRecalculate()}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            <RefreshCcw className={`h-4 w-4 ${recalculating ? 'animate-spin' : ''}`} />
            Recalculate
          </button>
        </div>
      </header>

      {recalcSummary && (
        <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700">
          {recalcSummary}
        </div>
      )}

      <div className="grid grid-cols-4 gap-3">
        {(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] as const).map((s) => (
          <div key={s} className="rounded-lg border border-slate-200 bg-white px-3 py-2">
            <div className="text-[10px] uppercase tracking-wide text-slate-500">{s}</div>
            <div className="text-lg font-semibold text-slate-900">{stats[s] ?? 0}</div>
          </div>
        ))}
      </div>

      {list.error && <ErrorState error={list.error} onRetry={list.reload} />}
      {list.loading && !list.data && <Spinner label="Loading risks…" />}
      {list.data && list.data.length === 0 && (
        <EmptyState
          title="No risks detected"
          detail="Populate the graph and recalculate to detect knowledge risks."
        />
      )}

      {list.data && list.data.length > 0 && (
        <div className="space-y-3">
          {list.data.map((risk) => (
            <Card key={risk.id}>
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    <SeverityBadge severity={risk.severity} />
                    <Badge tone="slate">{humanizeType(risk.risk_type)}</Badge>
                    <Badge tone={STATUS_TONES[risk.status] ?? 'slate'}>
                      {humanizeType(risk.status)}
                    </Badge>
                    {typeof risk.completeness === 'number' && (
                      <span className="text-xs text-slate-500">
                        completeness {percent(risk.completeness)}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    {NEXT_STATUS[risk.status]?.map((next) => (
                      <button
                        key={next}
                        type="button"
                        onClick={() => void onStatusChange(risk, next)}
                        className="text-xs px-2 py-1 rounded border border-slate-200 hover:bg-slate-50 text-slate-700"
                      >
                        → {humanizeType(next)}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="text-sm font-semibold text-slate-900">
                    {risk.affected_entity_name || risk.affected_entity_type}
                  </div>
                  <p className="text-sm text-slate-700 mt-1">{risk.description}</p>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-slate-100">
                  <div>
                    <div className="text-xs font-semibold text-slate-700">Suggested mitigation</div>
                    <p className="text-xs text-slate-600 mt-0.5">{risk.mitigation || '—'}</p>
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-slate-700">Detected</div>
                    <p className="text-xs text-slate-600 mt-0.5">
                      {formatDateTime(risk.detected_at) || '—'}
                    </p>
                  </div>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}