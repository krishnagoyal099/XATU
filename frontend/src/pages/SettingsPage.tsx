import { useState } from 'react'
import { Database, KeyRound, Info, RefreshCcw } from 'lucide-react'
import Card from '../components/Card'
import Spinner from '../components/Spinner'
import ErrorState from '../components/ErrorState'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import Badge from '../components/Badge'

export default function SettingsPage() {
  const health = useAsync(() => api.health(), [])
  const [seedLog, setSeedLog] = useState<string | null>(null)
  const [resetLog, setResetLog] = useState<string | null>(null)
  const [busySeed, setBusySeed] = useState(false)
  const [busyReset, setBusyReset] = useState(false)

  const onSeed = async (force = false) => {
    setBusySeed(true)
    setSeedLog(null)
    try {
      const res = await fetch(
        `/api/demo/seed${force ? '?force=true' : ''}`,
        { method: 'POST' },
      )
      const body = await res.json().catch(() => ({}))
      if (!res.ok) {
        setSeedLog(
          `Seed failed (HTTP ${res.status}): ${body.detail || 'unknown error'}`,
        )
      } else {
        setSeedLog(
          `Seeded ${body.people} people, ${body.projects} projects, ` +
            `${body.systems} systems, ${body.processes} processes, ` +
            `${body.documents} documents, ${body.relationships} relationships. ` +
            `${body.risks_detected} risks detected.`,
        )
      }
    } catch (err) {
      setSeedLog(err instanceof Error ? err.message : String(err))
    } finally {
      setBusySeed(false)
    }
  }

  const onReset = async () => {
    if (
      !confirm(
        'Reset the workspace? This deletes ALL graph data and uploaded documents.',
      )
    )
      return
    setBusyReset(true)
    setResetLog(null)
    try {
      const res = await fetch('/api/demo/reset', { method: 'DELETE' })
      const body = await res.json().catch(() => ({}))
      if (!res.ok) {
        setResetLog(
          `Reset failed (HTTP ${res.status}): ${body.detail || 'unknown error'}`,
        )
      } else {
        setResetLog(
          `Reset complete: ${body.nodes_deleted} nodes, ${body.uploads_deleted} files removed.`,
        )
        health.reload()
      }
    } catch (err) {
      setResetLog(err instanceof Error ? err.message : String(err))
    } finally {
      setBusyReset(false)
    }
  }

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Settings</h1>
        <p className="text-sm text-slate-500 mt-1">
          Workspace, database, and demo configuration.
        </p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card title="Database status" subtitle="Relate persistent store">
          {health.loading && !health.data && <Spinner />}
          {health.error && (
            <ErrorState error={health.error} onRetry={health.reload} />
          )}
          {health.data && (
            <div className="space-y-2 text-sm">
              <div className="flex items-center gap-2">
                <Database className="h-4 w-4 text-slate-400" />
                <span className="text-slate-700">Status:</span>
                <Badge
                  tone={health.data.database === 'connected' ? 'green' : 'red'}
                >
                  {health.data.database}
                </Badge>
              </div>
              <div className="text-xs text-slate-500">
                API version: {health.data.version}
              </div>
              <div className="text-xs text-slate-500">
                Store location is configured via <code>RELATE_STORE_PATH</code>{' '}
                (default: <code>data/relate_store/</code>).
              </div>
            </div>
          )}
        </Card>

        <Card
          title="LLM configuration"
          subtitle="Optional natural-language answer generation"
        >
          <div className="space-y-2 text-sm text-slate-700">
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-slate-400" />
              <span>API key is read from environment on the backend.</span>
            </div>
            <div className="text-xs text-slate-500">
              Set <code>LLM_API_KEY</code> (and optionally{' '}
              <code>LLM_MODEL</code>) in <code>backend/.env</code>. Without a
              key, <code>/api/ask</code> falls back to the deterministic
              template path and labels the response{' '}
              <code>answer_method: "template"</code>.
            </div>
          </div>
        </Card>

        <Card title="Workspace" subtitle="Demo configuration">
          <div className="space-y-2 text-sm text-slate-700">
            <div className="flex items-center gap-2">
              <Info className="h-4 w-4 text-slate-400" />
              <span>Workspace: KnowBefore Workspace</span>
            </div>
            <div className="text-xs text-slate-500">
              Demo data is fictional (Northstar Software Solutions). Seeding is
              explicit and never runs automatically on startup.
            </div>
          </div>
        </Card>

        <Card title="Demo data" subtitle="Seed or reset the workspace">
          <div className="space-y-3 text-sm">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busySeed}
                onClick={() => void onSeed(false)}
                className="px-3 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50 flex items-center gap-1.5"
              >
                <RefreshCcw
                  className={`h-4 w-4 ${busySeed ? 'animate-spin' : ''}`}
                />
                Seed demo data
              </button>
              <button
                type="button"
                disabled={busySeed}
                onClick={() => void onSeed(true)}
                className="px-3 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
              >
                Reset &amp; seed
              </button>
              <button
                type="button"
                disabled={busyReset}
                onClick={() => void onReset()}
                className="px-3 py-2 rounded-lg bg-rose-600 text-white text-sm font-medium hover:bg-rose-700 disabled:opacity-50"
              >
                Reset only
              </button>
            </div>
            {seedLog && (
              <div className="text-xs text-slate-700 bg-slate-50 border border-slate-200 rounded px-2 py-1.5">
                {seedLog}
              </div>
            )}
            {resetLog && (
              <div className="text-xs text-slate-700 bg-slate-50 border border-slate-200 rounded px-2 py-1.5">
                {resetLog}
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}