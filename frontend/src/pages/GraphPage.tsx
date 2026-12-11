import { useCallback, useEffect, useMemo, useState } from 'react'
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  Node,
  Edge,
  NodeProps,
  Handle,
  Position,
} from 'reactflow'
import { Search } from 'lucide-react'
import Card from '../components/Card'
import Badge from '../components/Badge'
import Spinner from '../components/Spinner'
import ErrorState from '../components/ErrorState'
import EmptyState from '../components/EmptyState'
import SeverityBadge from '../components/SeverityBadge'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import type { EntityDetail, GraphData, GraphNode } from '../types'

const NODE_COLORS: Record<string, { bg: string; border: string; text: string }> = {
  PERSON: { bg: '#dbeafe', border: '#3b82f6', text: '#1e3a8a' },
  PROJECT: { bg: '#ede9fe', border: '#8b5cf6', text: '#4c1d95' },
  CLIENT: { bg: '#dcfce7', border: '#22c55e', text: '#14532d' },
  SYSTEM: { bg: '#ffedd5', border: '#f97316', text: '#7c2d12' },
  PROCESS: { bg: '#cffafe', border: '#06b6d4', text: '#164e63' },
  DECISION: { bg: '#fef9c3', border: '#eab308', text: '#713f12' },
  DOCUMENT: { bg: '#f1f5f9', border: '#94a3b8', text: '#334155' },
  KNOWLEDGE_RISK: { bg: '#fee2e2', border: '#ef4444', text: '#7f1d1d' },
  CHUNK: { bg: '#f8fafc', border: '#cbd5e1', text: '#475569' },
  VENDOR: { bg: '#fce7f3', border: '#ec4899', text: '#831843' },
}

function nodeColor(label: string) {
  return NODE_COLORS[label] ?? NODE_COLORS.DOCUMENT
}

const TYPE_FILTERS = [
  'PERSON',
  'PROJECT',
  'CLIENT',
  'SYSTEM',
  'PROCESS',
  'DECISION',
  'DOCUMENT',
  'KNOWLEDGE_RISK',
] as const

function KnowledgeNode({ data }: NodeProps<{ node: GraphNode }>) {
  const colors = nodeColor(data.node.label)
  return (
    <div
      className="rounded-lg border-2 shadow-sm px-3 py-2 min-w-[140px] text-center"
      style={{ background: colors.bg, borderColor: colors.border, color: colors.text }}
    >
      <Handle type="target" position={Position.Top} style={{ opacity: 0 }} />
      <div className="text-[10px] font-semibold uppercase tracking-wide opacity-70">
        {data.node.label}
      </div>
      <div className="text-xs font-semibold mt-0.5 max-w-[160px] truncate">
        {data.node.name}
      </div>
      <Handle type="source" position={Position.Bottom} style={{ opacity: 0 }} />
    </div>
  )
}

const nodeTypes = { knowledgeNode: KnowledgeNode }

function circularLayout(nodes: GraphNode[]): Record<string, { x: number; y: number }> {
  const positions: Record<string, { x: number; y: number }> = {}
  const radius = Math.max(260, nodes.length * 35)
  const cx = radius + 100
  const cy = radius + 100
  nodes.forEach((node, i) => {
    const angle = (2 * Math.PI * i) / Math.max(nodes.length, 1)
    positions[node.id] = {
      x: cx + radius * Math.cos(angle),
      y: cy + radius * Math.sin(angle),
    }
  })
  return positions
}

export default function GraphPage() {
  const [nodeType, setNodeType] = useState<string>('')
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const graph = useAsync<GraphData>(
    () =>
      api.getGraph({
        node_type: nodeType || undefined,
        search: search || undefined,
        limit: 300,
      }),
    [nodeType, search],
  )

  const detail = useAsync<EntityDetail | null>(
    () => (selectedId ? api.getEntity(selectedId) : Promise.resolve(null)),
    [selectedId],
  )

  const { rfNodes, rfEdges } = useMemo(() => {
    if (!graph.data) return { rfNodes: [] as Node[], rfEdges: [] as Edge[] }
    const positions = circularLayout(graph.data.nodes)
    const rfNodes: Node[] = graph.data.nodes.map((node) => ({
      id: node.id,
      type: 'knowledgeNode',
      data: { node },
      position: positions[node.id] ?? { x: 0, y: 0 },
    }))
    const rfEdges: Edge[] = graph.data.edges.map((edge) => ({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      label: edge.type,
      type: 'default',
      style: { stroke: '#94a3b8', strokeWidth: 1.5 },
      labelStyle: { fontSize: 9, fill: '#475569' },
      animated: false,
    }))
    return { rfNodes, rfEdges }
  }, [graph.data])

  const onNodeClick = useCallback(
    (_: unknown, node: Node) => setSelectedId(node.id),
    [],
  )

  useEffect(() => {
    if (graph.data && selectedId && !graph.data.nodes.some((n) => n.id === selectedId)) {
      setSelectedId(null)
    }
  }, [graph.data, selectedId])

  return (
    <div className="space-y-4">
      <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Knowledge Graph</h1>
          <p className="text-sm text-slate-500 mt-1">
            Interactive visualization of connected organizational knowledge.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="h-4 w-4 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by name…"
              className="pl-8 pr-3 py-2 text-sm rounded-lg border border-slate-200 bg-white w-56 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <select
            value={nodeType}
            onChange={(e) => setNodeType(e.target.value)}
            className="py-2 px-3 text-sm rounded-lg border border-slate-200 bg-white"
          >
            <option value="">All types</option>
            {TYPE_FILTERS.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_360px] gap-4">
        <Card className="p-0">
          <div className="h-[70vh] min-h-[520px] relative">
            {graph.loading && !graph.data && (
              <div className="absolute inset-0 flex items-center justify-center bg-white/60 z-10">
                <Spinner label="Loading graph…" />
              </div>
            )}
            {graph.error && (
              <div className="p-4">
                <ErrorState error={graph.error} onRetry={graph.reload} />
              </div>
            )}
            {graph.data && rfNodes.length === 0 && (
              <div className="absolute inset-0 flex items-center justify-center p-8">
                <EmptyState
                  title="The graph is empty"
                  detail="Upload documents in the Documents page to start building the graph."
                />
              </div>
            )}
            {graph.data && rfNodes.length > 0 && (
              <ReactFlow
                nodes={rfNodes}
                edges={rfEdges}
                nodeTypes={nodeTypes}
                fitView
                onNodeClick={onNodeClick}
                proOptions={{ hideAttribution: true }}
              >
                <Background gap={24} size={1} color="#e2e8f0" />
                <Controls showInteractive={false} />
                <MiniMap pannable zoomable />
              </ReactFlow>
            )}
          </div>
          {graph.data && (
            <div className="px-4 py-2 border-t border-slate-200 text-xs text-slate-500 flex items-center justify-between">
              <span>
                {graph.data.total_nodes} node(s) · {graph.data.total_edges} edge(s)
              </span>
              <div className="flex flex-wrap gap-1.5">
                {TYPE_FILTERS.map((t) => (
                  <span key={t} className="flex items-center gap-1">
                    <span
                      className="inline-block h-2 w-2 rounded-full"
                      style={{ background: nodeColor(t).border }}
                    />
                    <span>{t}</span>
                  </span>
                ))}
              </div>
            </div>
          )}
        </Card>

        <Card title="Selected entity" subtitle="Details and neighborhood">
          {!selectedId && (
            <div className="text-xs text-slate-500 py-6 text-center">
              Click a node to inspect its connections and evidence.
            </div>
          )}
          {selectedId && detail.loading && !detail.data && <Spinner />}
          {selectedId && detail.error && <ErrorState error={detail.error} onRetry={detail.reload} />}
          {selectedId && detail.data && (
            <div className="space-y-3">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <Badge tone={detail.data.node.label === 'PERSON' ? 'blue' : 'slate'}>
                    {detail.data.node.label}
                  </Badge>
                  {detail.data.node.risk_count > 0 && (
                    <Badge tone="red">{detail.data.node.risk_count} risks</Badge>
                  )}
                </div>
                <div className="text-sm font-semibold text-slate-900">{detail.data.node.name}</div>
                {detail.data.node.description && (
                  <p className="text-xs text-slate-600 mt-1">{detail.data.node.description}</p>
                )}
              </div>

              <div>
                <div className="text-xs font-semibold text-slate-700 mb-1">
                  Outgoing ({detail.data.outgoing_edges.length})
                </div>
                {detail.data.outgoing_edges.length === 0 ? (
                  <div className="text-xs text-slate-500">None</div>
                ) : (
                  <ul className="space-y-1">
                    {detail.data.outgoing_edges.map((edge) => {
                      const neighbor = detail.data!.neighbors.find((n) => n.id === edge.target)
                      return (
                        <li key={edge.id} className="text-xs">
                          <Badge tone="slate">{edge.type}</Badge>{' '}
                          <span className="text-slate-700">{neighbor?.name ?? edge.target}</span>
                        </li>
                      )
                    })}
                  </ul>
                )}
              </div>

              <div>
                <div className="text-xs font-semibold text-slate-700 mb-1">
                  Incoming ({detail.data.incoming_edges.length})
                </div>
                {detail.data.incoming_edges.length === 0 ? (
                  <div className="text-xs text-slate-500">None</div>
                ) : (
                  <ul className="space-y-1">
                    {detail.data.incoming_edges.map((edge) => {
                      const neighbor = detail.data!.neighbors.find((n) => n.id === edge.source)
                      return (
                        <li key={edge.id} className="text-xs">
                          <span className="text-slate-700">{neighbor?.name ?? edge.source}</span>{' '}
                          <Badge tone="slate">{edge.type}</Badge>
                        </li>
                      )
                    })}
                  </ul>
                )}
              </div>

              {detail.data.associated_risks.length > 0 && (
                <div>
                  <div className="text-xs font-semibold text-slate-700 mb-1">Related risks</div>
                  <ul className="space-y-1">
                    {detail.data.associated_risks.map((r, i) => {
                      const risk = r as Record<string, unknown>
                      return (
                        <li key={i} className="flex items-center gap-1.5 text-xs">
                          <SeverityBadge severity={String(risk.severity ?? 'UNKNOWN')} />
                          <span>{String(risk.risk_type ?? '')}</span>
                        </li>
                      )
                    })}
                  </ul>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}