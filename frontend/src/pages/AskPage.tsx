import { FormEvent, useState } from 'react'
import { Send, FileText } from 'lucide-react'
import Card from '../components/Card'
import Badge from '../components/Badge'
import Spinner from '../components/Spinner'
import ErrorState from '../components/ErrorState'
import { api } from '../services/api'
import type { AskResponse } from '../types'

interface Turn {
  question: string
  response: AskResponse
}

const SUGGESTIONS = [
  'What knowledge would we lose if Rahul left?',
  'Who owns the Payment Migration project?',
  'Which systems have only one known knowledge holder?',
  'Which critical processes are undocumented?',
  'Which risks affect our most critical systems?',
]

export default function AskPage() {
  const [question, setQuestion] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<Error | null>(null)

  const submit = async (value: string) => {
    const trimmed = value.trim()
    if (!trimmed || loading) return
    setLoading(true)
    setError(null)
    try {
      const response = await api.ask(trimmed)
      setTurns((prev) => [...prev, { question: trimmed, response }])
      setQuestion('')
    } catch (err) {
      setError(err instanceof Error ? err : new Error(String(err)))
    } finally {
      setLoading(false)
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    void submit(question)
  }

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">Ask KnowBefore</h1>
        <p className="text-sm text-slate-500 mt-1">
          Natural-language questions answered strictly from the knowledge graph, with evidence.
        </p>
      </header>

      <Card>
        <div className="space-y-3 mb-4">
          <div className="flex flex-wrap gap-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => void submit(s)}
                disabled={loading}
                className="text-xs px-2.5 py-1.5 rounded-full border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 disabled:opacity-50"
              >
                {s}
              </button>
            ))}
          </div>
          <form onSubmit={onSubmit} className="flex gap-2">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about people, systems, projects, or risks…"
              className="flex-1 px-3 py-2 text-sm rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <button
              type="submit"
              disabled={!question.trim() || loading}
              className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 disabled:opacity-50 flex items-center gap-1.5"
            >
              <Send className="h-4 w-4" />
              Ask
            </button>
          </form>
        </div>

        {error && <ErrorState error={error} onRetry={() => void submit(question)} />}
        {loading && <Spinner label="Interpreting question and querying the graph…" />}

        {!loading && turns.length === 0 && !error && (
          <div className="text-xs text-slate-500 text-center py-6">
            Ask a question to begin. Answers include evidence references pulled from the graph.
          </div>
        )}

        <div className="space-y-4">
          {turns.map((turn, i) => (
            <div key={i} className="border-t border-slate-100 pt-4">
              <div className="flex items-start gap-2 mb-2">
                <Badge tone="blue">You</Badge>
                <span className="text-sm text-slate-800">{turn.question}</span>
              </div>
              <div className="pl-2 border-l-2 border-slate-100">
                <div className="flex items-center gap-2 text-xs text-slate-500 mb-1">
                  <Badge tone="violet">{turn.response.intent}</Badge>
                  <span>answer: {turn.response.answer_method}</span>
                  <span>confidence: {(turn.response.confidence * 100).toFixed(0)}%</span>
                </div>
                <p className="text-sm text-slate-900 whitespace-pre-wrap">{turn.response.answer}</p>

                {turn.response.entities.length > 0 && (
                  <div className="mt-3">
                    <div className="text-xs font-semibold text-slate-700 mb-1">Entities</div>
                    <div className="flex flex-wrap gap-1.5">
                      {turn.response.entities.map((e) => (
                        <Badge key={e.id} tone="slate">
                          {e.type}: {e.name}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {turn.response.evidence.length > 0 && (
                  <div className="mt-3">
                    <div className="text-xs font-semibold text-slate-700 mb-1">Evidence</div>
                    <ul className="space-y-2">
                      {turn.response.evidence.map((ev, j) => (
                        <li
                          key={j}
                          className="rounded-lg border border-slate-200 bg-slate-50/60 px-3 py-2 text-xs"
                        >
                          <div className="flex items-center gap-1.5 text-slate-600 mb-1">
                            <FileText className="h-3.5 w-3.5" />
                            <span className="font-medium">
                              {ev.document_name || ev.document_id || 'document'}
                            </span>
                            {ev.chunk_id && <span className="text-slate-400">· {ev.chunk_id}</span>}
                            <span className="text-slate-400">
                              · confidence {Math.round((ev.confidence || 0) * 100)}%
                            </span>
                          </div>
                          <p className="text-slate-800 whitespace-pre-wrap">{ev.text}</p>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {turn.response.notes.length > 0 && (
                  <ul className="mt-2 text-xs text-amber-700">
                    {turn.response.notes.map((n, j) => (
                      <li key={j}>· {n}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  )
}