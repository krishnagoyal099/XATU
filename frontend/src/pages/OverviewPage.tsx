import {
  Users,
  FolderKanban,
  Server,
  Workflow,
  FileText,
  GitBranch,
  ShieldAlert,
  Building2,
  Gavel,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import Card from '../components/Card'
import SummaryCard from '../components/SummaryCard'
import Spinner from '../components/Spinner'
import ErrorState from '../components/ErrorState'
import EmptyState from '../components/EmptyState'
import SeverityBadge from '../components/SeverityBadge'
import RiskSeverityChart from '../components/charts/RiskSeverityChart'
import RiskCategoryChart from '../components/charts/RiskCategoryChart'
import ConcentrationChart from '../components/charts/ConcentrationChart'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'

export default function OverviewPage() {
  const summary = useAsync(() => api.getSummary(), [])
  const distribution = useAsync(() => api.getRiskDistribution(), [])
  const concentration = useAsync(() => api.getConcentration(), [])
  const critical = useAsync(() => api.listRisks({ severity: 'CRITICAL' }), [])
  const recentDocs = useAsync(() => api.listDocuments().catch(() => [] as never), [])

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Overview</h1>
        <p className="text-sm text-slate-500 mt-1">
          Workspace: <span className="font-medium text-slate-700">KnowBefore Workspace</span>
        </p>
      </header>

      {summary.error && <ErrorState error={summary.error} onRetry={summary.reload} />}
      {summary.loading && !summary.data && <Spinner label="Loading workspace metrics…" />}
      {summary.data && (
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-4">
          <SummaryCard label="People" value={summary.data.people} Icon={Users} tone="blue" />
          <SummaryCard label="Projects" value={summary.data.projects} Icon={FolderKanban} tone="violet" />
          <SummaryCard label="Clients" value={summary.data.clients} Icon={Building2} tone="emerald" />
          <SummaryCard label="Systems" value={summary.data.systems} Icon={Server} tone="orange" />
          <SummaryCard label="Processes" value={summary.data.processes} Icon={Workflow} tone="cyan" />
          <SummaryCard label="Decisions" value={summary.data.decisions} Icon={Gavel} tone="amber" />
          <SummaryCard label="Documents" value={summary.data.documents} Icon={FileText} tone="slate" />
          <SummaryCard label="Relationships" value={summary.data.relationships} Icon={GitBranch} tone="blue" />
          <SummaryCard label="Risks" value={summary.data.risks} Icon={ShieldAlert} tone="rose" />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Risk distribution" subtitle="Detected risks by severity">
          {distribution.loading && !distribution.data && <Spinner />}
          {distribution.error && <ErrorState error={distribution.error} onRetry={distribution.reload} />}
          {distribution.data && <RiskSeverityChart data={distribution.data.by_severity} />}
        </Card>

        <Card title="Risks by category" subtitle="Breakdown of detected risk types">
          {distribution.loading && !distribution.data && <Spinner />}
          {distribution.error && <ErrorState error={distribution.error} onRetry={distribution.reload} />}
          {distribution.data && <RiskCategoryChart data={distribution.data.by_type} />}
        </Card>
      </div>

      <Card
        title="Knowledge concentration"
        subtitle="People connected to the most critical systems and processes (not a performance ranking)"
      >
        {concentration.loading && !concentration.data && <Spinner />}
        {concentration.error && <ErrorState error={concentration.error} onRetry={concentration.reload} />}
        {concentration.data && <ConcentrationChart data={concentration.data} />}
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card
          title="Critical risks"
          subtitle="Highest severity risks currently open"
          actions={
            <Link to="/risks" className="text-xs font-medium text-blue-600 hover:text-blue-700">
              View all
            </Link>
          }
        >
          {critical.loading && !critical.data && <Spinner />}
          {critical.error && <ErrorState error={critical.error} onRetry={critical.reload} />}
          {critical.data && critical.data.length === 0 && (
            <EmptyState title="No critical risks" detail="The graph has no CRITICAL-severity risks recorded." />
          )}
          {critical.data && critical.data.length > 0 && (
            <ul className="divide-y divide-slate-100">
              {critical.data.slice(0, 5).map((risk) => (
                <li key={risk.id} className="py-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-sm font-medium text-slate-900 truncate">
                        {risk.affected_entity_name || risk.risk_type}
                      </div>
                      <div className="text-xs text-slate-500 line-clamp-2">{risk.description}</div>
                    </div>
                    <SeverityBadge severity={risk.severity} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card
          title="Recent documents"
          subtitle="Content contributing to the knowledge graph"
          actions={
            <Link to="/documents" className="text-xs font-medium text-blue-600 hover:text-blue-700">
              Manage
            </Link>
          }
        >
          {recentDocs.loading && !recentDocs.data && <Spinner />}
          {recentDocs.data && recentDocs.data.length === 0 && (
            <EmptyState title="No documents yet" detail="Upload documents to start building the graph." />
          )}
          {recentDocs.data && recentDocs.data.length > 0 && (
            <ul className="divide-y divide-slate-100">
              {recentDocs.data.slice(0, 5).map((doc) => (
                <li key={doc.id} className="py-2.5 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-900 truncate">{doc.filename}</div>
                    <div className="text-xs text-slate-500">{doc.file_type || 'file'}</div>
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