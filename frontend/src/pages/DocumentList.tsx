import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { Document } from '../types'

export default function DocumentList() {
  const [documents, setDocuments] = useState<Document[]>([])
  const [onlyPending, setOnlyPending] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api
      .listDocuments(onlyPending ? { action_pending: true } : undefined)
      .then((docs) => {
        if (!cancelled) setDocuments(docs)
      })
      .catch((err) => !cancelled && setError(String(err)))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [onlyPending])

  return (
    <div className="mx-auto flex max-w-md flex-col gap-3">
      <label className="flex items-center gap-2 text-sm text-stone-600">
        <input
          type="checkbox"
          checked={onlyPending}
          onChange={(e) => setOnlyPending(e.target.checked)}
        />
        Csak a nyitott teendők
      </label>

      {loading && <p className="text-sm text-stone-400">Betöltés...</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}
      {!loading && documents.length === 0 && (
        <p className="text-sm text-stone-400">Még nincs feltöltött dokumentum.</p>
      )}

      {documents.map((doc) => (
        <Link
          key={doc.id}
          to={`/documents/${doc.id}`}
          className="flex gap-3 rounded-2xl border border-stone-200 bg-white p-3"
        >
          <div className="flex-1">
            <p className="text-xs uppercase tracking-wide text-stone-400">{doc.category}</p>
            <p className="font-medium">{doc.summary_short}</p>
            <p className="text-xs text-stone-400">
              {new Date(doc.created_at).toLocaleDateString('hu-HU')}
            </p>
          </div>
          {doc.action_required && !doc.action_done && (
            <span className="h-fit rounded-full bg-amber-100 px-2 py-1 text-xs font-medium text-amber-700">
              teendő
            </span>
          )}
        </Link>
      ))}
    </div>
  )
}
