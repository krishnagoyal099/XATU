
import { ChangeEvent, useRef, useState } from 'react'
import { Trash2, Upload, FileText } from 'lucide-react'
import Card from '../components/Card'
import Spinner from '../components/Spinner'
import ErrorState from '../components/ErrorState'
import EmptyState from '../components/EmptyState'
import { useAsync } from '../hooks/useAsync'
import { api, ApiError } from '../services/api'
import { formatDateTime } from '../utils/format'
import type { DocumentSummary } from '../types'

export default function DocumentsPage() {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [detail, setDetail] = useState<DocumentSummary | null>(null)
  const [detailContent, setDetailContent] = useState<string | null>(null)
  const [detailError, setDetailError] = useState<string | null>(null)

  const list = useAsync(() => api.listDocuments(), [])

  const onFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? [])
    if (!files.length) return
    setUploading(true)
    setUploadError(null)
    try {
      await api.uploadDocuments(files)
      list.reload()
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : String(err))
    } finally {
      setUploading(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  const onDelete = async (doc: DocumentSummary) => {
    if (!doc.id) {
      alert(
        `Cannot delete "${doc.filename}": the backend did not return a document id. ` +
          `Open DevTools → Console to see the raw payload.`,
      )
      return
    }

    if (!confirm(`Delete '${doc.filename}' and its extracted content?`)) return

    try {
      await api.deleteDocument(doc.id)
    } catch (err) {
      // A 404 means the document is already gone (or the id doesn't match
      // what this Phase 4 backend expects). Treat it as success for the UI
      // and surface the mismatch in the console rather than blocking the user.
      if (err instanceof ApiError && err.status === 404) {
        // eslint-disable-next-line no-console
        console.warn(
          '[documents] DELETE returned 404 for id "%s". The backend may expect a different identifier.',
          doc.id,
        )
      } else {
        alert(err instanceof Error ? err.message : String(err))
        return
      }
    }

    if (detail?.id === doc.id) {
      setDetail(null)
      setDetailContent(null)
    }
    list.reload()
  }

  const onSelect = async (doc: DocumentSummary) => {
    setDetail(doc)
    setDetailContent(null)
    setDetailError(null)
    try {
      const content = await api.getDocumentContent(doc.id)
      setDetailContent(content.content)
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : String(err))
    }
  }

  return (
    <div className="space-y-4">
      <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Documents</h1>
          <p className="text-sm text-slate-500 mt-1">
            Upload organizational documents; extracted entities and relationships feed the graph.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            ref={inputRef}
            type="file"
            multiple
            onChange={onFileChange}
            className="hidden"
            accept=".pdf,.docx,.txt,.md,.csv,.json"
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => inputRef.current?.click()}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            <Upload className="h-4 w-4" />
            {uploading ? 'Uploading…' : 'Upload'}
          </button>
        </div>
      </header>

      {uploadError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          {uploadError}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_420px] gap-4">
        <Card>
          {list.error && <ErrorState error={list.error} onRetry={list.reload} />}
          {list.loading && !list.data && <Spinner label="Loading documents…" />}
          {list.data && list.data.length === 0 && (
            <EmptyState
              title="No documents yet"
              detail="Upload PDFs, DOCX, TXT, Markdown, CSV, or JSON files to start."
            />
          )}
          {list.data && list.data.length > 0 && (
            <ul className="divide-y divide-slate-100">
              {list.data.map((doc) => (
                <li
                  key={doc.id}
                  onClick={() => void onSelect(doc)}
                  className={`py-3 flex items-center justify-between gap-2 cursor-pointer hover:bg-slate-50 rounded px-2 ${
                    detail?.id === doc.id ? 'bg-blue-50' : ''
                  }`}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-slate-400 shrink-0" />
                      <span className="text-sm font-medium text-slate-900 truncate">
                        {doc.filename}
                      </span>
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5">
                      {doc.file_type} · uploaded {formatDateTime(doc.upload_date)}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation()
                      void onDelete(doc)
                    }}
                    className="p-1.5 rounded hover:bg-rose-50 text-slate-500 hover:text-rose-600"
                    aria-label="Delete"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Document preview" subtitle={detail?.filename ?? 'Select a document'}>
          {!detail && (
            <div className="text-xs text-slate-500 py-6 text-center">
              Click a document to view extracted text.
            </div>
          )}
          {detail && detailError && (
            <div className="text-xs text-rose-700">{detailError}</div>
          )}
          {detail && !detailError && detailContent === null && <Spinner label="Loading content…" />}
          {detail && detailContent !== null && (
            <pre className="text-xs whitespace-pre-wrap break-words max-h-[60vh] overflow-auto bg-slate-50 border border-slate-200 rounded-lg p-3 text-slate-800">
              {detailContent || '(No extracted text available.)'}
            </pre>
          )}
        </Card>
      </div>
    </div>
  )
}
