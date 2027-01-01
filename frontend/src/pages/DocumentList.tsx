import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { Category, Document } from '../types'

const ACTIONS_WIDTH = 160 // two 80px action buttons revealed by the swipe

type DragState = { startX: number; startY: number; startOffset: number; axis: 'x' | 'y' | null }

function DocumentRow({
  doc,
  onArchive,
  onDelete,
}: {
  doc: Document
  onArchive: (doc: Document) => void
  onDelete: (doc: Document) => void
}) {
  const [offset, setOffset] = useState(0)
  const drag = useRef<DragState | null>(null)

  function handleTouchStart(e: React.TouchEvent) {
    const touch = e.touches[0]
    drag.current = { startX: touch.clientX, startY: touch.clientY, startOffset: offset, axis: null }
  }

  function handleTouchMove(e: React.TouchEvent) {
    const state = drag.current
    if (!state) return
    const touch = e.touches[0]
    const dx = touch.clientX - state.startX
    const dy = touch.clientY - state.startY
    if (state.axis === null) {
      if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return
      state.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y'
    }
    if (state.axis !== 'x') return
    e.preventDefault()
    setOffset(Math.min(0, Math.max(-ACTIONS_WIDTH, state.startOffset + dx)))
  }

  function handleTouchEnd() {
    const state = drag.current
    drag.current = null
    if (!state || state.axis !== 'x') return
    setOffset((current) => (current < -ACTIONS_WIDTH / 2 ? -ACTIONS_WIDTH : 0))
  }

  return (
    <li className="relative overflow-hidden rounded-2xl border border-stone-200 bg-white">
      <div className="absolute inset-y-0 right-0 flex">
        <button
          type="button"
          onClick={() => {
            setOffset(0)
            onArchive(doc)
          }}
          className="flex w-20 items-center justify-center bg-stone-400 text-sm font-medium text-white"
        >
          Archive
        </button>
        <button
          type="button"
          onClick={() => {
            setOffset(0)
            onDelete(doc)
          }}
          className="flex w-20 items-center justify-center bg-red-600 text-sm font-medium text-white"
        >
          Delete
        </button>
      </div>

      <Link
        to={`/documents/${doc.id}`}
        onTouchStart={handleTouchStart}
        onTouchMove={handleTouchMove}
        onTouchEnd={handleTouchEnd}
        onClick={(e) => {
          if (offset !== 0) {
            e.preventDefault()
            setOffset(0)
          }
        }}
        style={{
          transform: `translateX(${offset}px)`,
          transition: drag.current ? 'none' : 'transform 150ms ease-out',
        }}
        className="relative flex gap-3 bg-white p-3"
      >
        <div className="flex-1">
          <p className="text-xs uppercase tracking-wide text-stone-400">{doc.category}</p>
          <p className="font-medium">{doc.summary_short}</p>
          <p className="text-xs text-stone-400">
            {new Date(doc.created_at).toLocaleDateString()}
          </p>
        </div>
        {doc.action_required && !doc.action_done && (
          <span className="h-fit rounded-full bg-amber-100 px-2 py-1 text-xs font-medium text-amber-700">
            action needed
          </span>
        )}
      </Link>
    </li>
  )
}

export default function DocumentList() {
  const [documents, setDocuments] = useState<Document[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null)
  const [onlyPending, setOnlyPending] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.listCategories().then(setCategories).catch(() => {})
  }, [])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    const filters: { category?: string; action_pending?: boolean } = {}
    if (onlyPending) filters.action_pending = true
    if (selectedCategory) filters.category = selectedCategory
    api
      .listDocuments(filters)
      .then((docs) => {
        if (!cancelled) setDocuments(docs)
      })
      .catch((err) => !cancelled && setError(String(err)))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [onlyPending, selectedCategory])

  async function handleArchive(doc: Document) {
    try {
      await api.setDocumentArchived(doc.id, true)
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id))
    } catch (err) {
      setError(String(err))
    }
  }

  async function handleDelete(doc: Document) {
    if (!window.confirm(`Delete "${doc.summary_short}"? This cannot be undone.`)) return
    try {
      await api.deleteDocument(doc.id)
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id))
    } catch (err) {
      setError(String(err))
    }
  }

  return (
    <div className="mx-auto flex max-w-md flex-col gap-3">
      <label className="flex items-center gap-2 text-sm text-stone-600">
        <input
          type="checkbox"
          checked={onlyPending}
          onChange={(e) => setOnlyPending(e.target.checked)}
        />
        Only show pending actions
      </label>

      {categories.length > 0 && (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setSelectedCategory(null)}
            className={`rounded-full px-3 py-1 text-xs font-medium ${
              selectedCategory === null ? 'bg-stone-800 text-white' : 'bg-stone-100 text-stone-600'
            }`}
          >
            All
          </button>
          {categories.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setSelectedCategory(c.name)}
              className={`rounded-full px-3 py-1 text-xs font-medium ${
                selectedCategory === c.name ? 'bg-stone-800 text-white' : 'bg-stone-100 text-stone-600'
              }`}
            >
              {c.name}
            </button>
          ))}
        </div>
      )}

      <p className="text-xs text-stone-400">Swipe an item left for more actions.</p>

      {loading && <p className="text-sm text-stone-400">Loading...</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}
      {!loading && documents.length === 0 && (
        <p className="text-sm text-stone-400">No documents uploaded yet.</p>
      )}

      <ul className="flex flex-col gap-3">
        {documents.map((doc) => (
          <DocumentRow key={doc.id} doc={doc} onArchive={handleArchive} onDelete={handleDelete} />
        ))}
      </ul>
    </div>
  )
}
