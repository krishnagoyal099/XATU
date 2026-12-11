export interface HealthResponse {
  status: 'ok' | 'error'
  database: 'connected' | 'unavailable'
  version: string
}

export interface EvidenceItem {
  id: string
  document_id: string
  document_name: string
  chunk_id: string
  text: string
  confidence: number
  created_at?: string
}

export interface GraphNode {
  id: string
  label: string
  name: string
  description: string
  properties: Record<string, unknown>
  risk_count: number
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  type: string
  confidence: number
  evidence: EvidenceItem[]
  properties: Record<string, unknown>
}

export interface GraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
  total_nodes: number
  total_edges: number
}

export interface EntityDetail {
  node: GraphNode
  incoming_edges: GraphEdge[]
  outgoing_edges: GraphEdge[]
  neighbors: GraphNode[]
  supporting_documents: Record<string, unknown>[]
  associated_risks: Record<string, unknown>[]
}

export interface EntitySearchResult {
  id: string
  name: string
  label: string
  description: string
}

export type Severity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW'
export type RiskStatus = 'OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'ACCEPTED'

export interface RiskSummary {
  id: string
  risk_type: string
  severity: Severity | string
  description: string
  status: RiskStatus | string
  affected_entity_id: string
  affected_entity_name: string
  affected_entity_type: string
  detected_at: string
  mitigation: string
  completeness: number
}

export interface RiskDetail extends RiskSummary {
  supporting_relationship_ids: string[]
  evidence_references: Record<string, unknown>[]
}

export interface RiskRecalculateResult {
  created: number
  updated: number
  removed: number
  total_detected: number
  recalculated_at: string
}

export interface AskEntityRef {
  id: string
  name: string
  type: string
}

export interface AskResultItem {
  category: string
  label: string
  rows: Record<string, unknown>[]
}

export interface AskEvidence {
  relationship_id: string
  document_id: string
  document_name: string
  chunk_id: string
  text: string
  confidence: number
}

export interface AskResponse {
  question: string
  answer: string
  intent: string
  classifier_method: 'deterministic'
  answer_method: 'template' | 'llm'
  entities: AskEntityRef[]
  results: AskResultItem[]
  evidence: AskEvidence[]
  confidence: number
  notes: string[]
}

export interface DashboardSummary {
  people: number
  projects: number
  clients: number
  systems: number
  processes: number
  decisions: number
  vendors: number
  documents: number
  relationships: number
  risks: number
}

export interface RiskBucket {
  label: string
  count: number
}

export interface RiskDistribution {
  by_severity: RiskBucket[]
  by_type: RiskBucket[]
}

export interface ConcentrationRow {
  person_id: string
  person_name: string
  critical_systems: number
  critical_processes: number
  total_critical: number
}

export interface DocumentSummary {
  id: string
  filename: string
  file_type: string
  upload_date: string
  status?: string
  extraction_method?: string
  chunk_count?: number
  entity_count?: number
  relationship_count?: number
  warnings?: string[]
}