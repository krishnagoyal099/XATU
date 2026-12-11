import axios, { AxiosError } from 'axios'
import type {
  AskResponse,
  ConcentrationRow,
  DashboardSummary,
  DocumentSummary,
  EntityDetail,
  EntitySearchResult,
  GraphData,
  HealthResponse,
  RiskDetail,
  RiskDistribution,
  RiskRecalculateResult,
  RiskStatus,
  RiskSummary,
} from '../types'

const client = axios.create({
  baseURL: '/api',
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

export class ApiError extends Error {
  status?: number
  constructor(message: string, status?: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function normalizeError(err: unknown): Error {
  if (err instanceof AxiosError) {
    const detail =
      (err.response?.data as { detail?: string; message?: string } | undefined)?.detail ||
      (err.response?.data as { message?: string } | undefined)?.message ||
      err.message
    return new ApiError(detail || 'Request failed', err.response?.status)
  }
  return err instanceof Error ? err : new Error(String(err))
}

async function call<T>(fn: () => Promise<{ data: T }>): Promise<T> {
  try {
    const res = await fn()
    return res.data
  } catch (err) {
    throw normalizeError(err)
  }
}

// ---- Document normalization ----------------------------------------------
// Phase 4 is authoritative on its payload shape; the frontend tolerates the
// most common variations. When we cannot derive an id, we LOG the raw shape
// so the contract mismatch is visible in DevTools instead of being hidden.

type RawDoc = Record<string, unknown>

function pickString(
  raw: RawDoc,
  keys: string[],
  fallback = '',
): string {
  for (const key of keys) {
    const value = raw[key]
    if (typeof value === 'string' && value.trim()) return value
    if (typeof value === 'number') return String(value)
  }
  return fallback
}

function pickNumber(raw: RawDoc, keys: string[]): number | undefined {
  for (const key of keys) {
    const value = raw[key]
    if (typeof value === 'number' && Number.isFinite(value)) return value
    if (typeof value === 'string' && value.trim() && !Number.isNaN(Number(value))) {
      return Number(value)
    }
  }
  return undefined
}

function normalizeDocument(raw: unknown): DocumentSummary {
  const r = (raw ?? {}) as RawDoc

  const id = pickString(r, [
    'id',
    'document_id',
    'documentId',
    'doc_id',
    'docId',
    'uuid',
  ])
  const filename = pickString(r, ['filename', 'file_name', 'fileName', 'name'])

  if (!id) {
    // eslint-disable-next-line no-console
    console.warn(
      '[documents] Backend did not return an `id` for this document. Raw payload:',
      raw,
    )
  }

  const warnings = Array.isArray(r.warnings)
    ? (r.warnings as unknown[]).map((w) => String(w))
    : undefined

  return {
    // If the backend truly has no id, fall back to the filename so the row
    // still renders and delete is attempted against the filename; the
    // backend will 404 if that is not the canonical identifier, and the
    // delete handler now handles 404 gracefully.
    id: id || filename,
    filename: filename || '(unnamed)',
    file_type: pickString(r, ['file_type', 'fileType', 'extension', 'mime_type']),
    upload_date: pickString(r, [
      'upload_date',
      'uploadDate',
      'created_at',
      'createdAt',
      'uploaded_at',
    ]),
    status: pickString(r, ['status', 'processing_status']) || undefined,
    extraction_method: pickString(r, ['extraction_method', 'extractionMethod']) || undefined,
    chunk_count: pickNumber(r, ['chunk_count', 'chunkCount']),
    entity_count: pickNumber(r, ['entity_count', 'entityCount']),
    relationship_count: pickNumber(r, ['relationship_count', 'relationshipCount']),
    warnings,
  }
}

function unwrapList(payload: unknown): unknown[] {
  if (Array.isArray(payload)) return payload
  if (payload && typeof payload === 'object') {
    for (const key of ['documents', 'items', 'data', 'results']) {
      const inner = (payload as Record<string, unknown>)[key]
      if (Array.isArray(inner)) return inner
    }
  }
  return []
}

export const api = {
  // Health
  health: () => call<HealthResponse>(() => client.get('/health')),

  // Graph
  getGraph: (params?: { node_type?: string; search?: string; limit?: number }) =>
    call<GraphData>(() => client.get('/graph', { params })),
  getEntity: (id: string) =>
    call<EntityDetail>(() => client.get(`/graph/entity/${encodeURIComponent(id)}`)),
  searchEntities: (q: string, limit = 20) =>
    call<EntitySearchResult[]>(() => client.get('/graph/search', { params: { q, limit } })),

  // Risks
  listRisks: (params?: { severity?: string; status?: string; risk_type?: string }) =>
    call<RiskSummary[]>(() => client.get('/risks', { params })),
  getRisk: (id: string) =>
    call<RiskDetail>(() => client.get(`/risks/${encodeURIComponent(id)}`)),
  recalculateRisks: () =>
    call<RiskRecalculateResult>(() => client.post('/risks/recalculate')),
  updateRiskStatus: (id: string, status: RiskStatus) =>
    call<RiskSummary>(() => client.patch(`/risks/${encodeURIComponent(id)}`, { status })),

  // Ask
  ask: (question: string) =>
    call<AskResponse>(() => client.post('/ask', { question })),

  // Dashboard
  getSummary: () => call<DashboardSummary>(() => client.get('/dashboard/summary')),
  getRiskDistribution: () =>
    call<RiskDistribution>(() => client.get('/dashboard/risks')),
  getConcentration: () =>
    call<ConcentrationRow[]>(() => client.get('/dashboard/concentration')),

  // Documents — shape-tolerant
  listDocuments: async (): Promise<DocumentSummary[]> => {
    const raw = await call<unknown>(() => client.get('/documents'))
    return unwrapList(raw).map(normalizeDocument)
  },
  getDocument: async (id: string) => {
    const raw = await call<unknown>(() =>
      client.get(`/documents/${encodeURIComponent(id)}`),
    )
    const r = (raw ?? {}) as Record<string, unknown>
    const docRaw = (r.document as unknown) ?? raw
    return {
      document: normalizeDocument(docRaw),
      chunks: Array.isArray(r.chunks) ? (r.chunks as unknown[]) : [],
      entities: Array.isArray(r.entities) ? (r.entities as unknown[]) : [],
    }
  },
  getDocumentContent: async (id: string) => {
    const raw = await call<unknown>(() =>
      client.get(`/documents/${encodeURIComponent(id)}/content`),
    )
    if (typeof raw === 'string') return { content: raw }
    const r = (raw ?? {}) as Record<string, unknown>
    return {
      content: typeof r.content === 'string' ? r.content : '',
    }
  },
  deleteDocument: (id: string) =>
    call<{ deleted: boolean }>(() =>
      client.delete(`/documents/${encodeURIComponent(id)}`),
    ),
  uploadDocuments: (files: File[]) => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    return call<unknown[]>(() =>
      client.post('/documents/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      }),
    )
  },
}