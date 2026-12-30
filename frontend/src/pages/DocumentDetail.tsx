import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import type { Document } from '../types'

export default function DocumentDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [doc, setDoc] = useState<Document | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!id) return
    api.getDocument(id).then(setDoc).catch((err) => setError(String(err)))
  }, [id])

  async function toggleDone() {
    if (!doc) return
    setSaving(true)
    try {
      const updated = await api.setDocumentActionDone(doc.id, !doc.action_done)
      setDoc(updated)
    } catch (err) {
      setError(String(err))
    } finally {
      setSaving(false)
    }
  }

  async function toggleArchived() {
    if (!doc) return
    setSaving(true)
    try {
      const updated = await api.setDocumentArchived(doc.id, !doc.archived)
      setDoc(updated)
    } catch (err) {
      setError(String(err))
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete() {
    if (!doc) return
    if (!window.confirm(`Delete "${doc.summary_short}"? This cannot be undone.`)) return
    setSaving(true)
    try {
      await api.deleteDocument(doc.id)
      navigate('/documents')
    } catch (err) {
      setError(String(err))
      setSaving(false)
    }
  }

  if (error) return <p className="text-sm text-red-600">{error}</p>
  if (!doc) return <p className="text-sm text-stone-400">Loading...</p>

  return (
    <div className="mx-auto flex max-w-md flex-col gap-4">
      <div className="flex items-center justify-between">
        <button type="button" onClick={() => navigate(-1)} className="text-sm text-stone-500">
          ← Back
        </button>
        <div className="flex gap-4">
          <button
            type="button"
            onClick={() => void toggleArchived()}
            disabled={saving}
            className="text-sm font-medium text-stone-500 disabled:opacity-60"
          >
            {doc.archived ? 'Unarchive' : 'Archive'}
          </button>
          <button
            type="button"
            onClick={() => void handleDelete()}
            disabled={saving}
            className="text-sm font-medium text-red-600 disabled:opacity-60"
          >
            Delete
          </button>
        </div>
      </div>

      <img
        src={`api/documents/${doc.id}/image`}
        alt={doc.summary_short}
        className="w-full rounded-2xl border border-stone-200 object-contain"
      />

      <div className="rounded-2xl border border-stone-200 bg-white p-4">
        <p className="text-xs uppercase tracking-wide text-stone-400">{doc.category}</p>
        <p className="mt-1 font-semibold">{doc.summary_short}</p>
        <p className="mt-2 text-sm text-stone-600 whitespace-pre-wrap">{doc.summary_long}</p>
      </div>

      {doc.action_required && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">Action needed: {doc.action_note}</p>
          {doc.due_date && (
            <p className="mt-1 text-xs text-amber-700">Due date: {doc.due_date}</p>
          )}
          <label className="mt-3 flex items-center gap-2 text-sm text-amber-800">
            <input
              type="checkbox"
              checked={doc.action_done}
              disabled={saving}
              onChange={() => void toggleDone()}
            />
            Done
          </label>
        </div>
      )}
    </div>
  )
}
