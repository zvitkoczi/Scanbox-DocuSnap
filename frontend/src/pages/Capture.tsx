import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { Document, MeterReading } from '../types'

type Mode = 'document' | 'meter'
type Status = 'idle' | 'uploading' | 'error'

export default function Capture() {
  const [mode, setMode] = useState<Mode>('document')
  const [status, setStatus] = useState<Status>('idle')
  const [error, setError] = useState<string | null>(null)
  const [lastDocument, setLastDocument] = useState<Document | null>(null)
  const [lastMeter, setLastMeter] = useState<MeterReading | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  async function handleFile(file: File) {
    setStatus('uploading')
    setError(null)
    setLastDocument(null)
    setLastMeter(null)
    try {
      if (mode === 'document') {
        const doc = await api.uploadDocument(file)
        setLastDocument(doc)
      } else {
        const reading = await api.uploadMeterPhoto(file)
        setLastMeter(reading)
      }
      setStatus('idle')
    } catch (err) {
      setStatus('error')
      setError(err instanceof Error ? err.message : String(err))
    }
  }

  return (
    <div className="mx-auto flex max-w-md flex-col gap-4">
      <div className="flex rounded-full bg-stone-200 p-1">
        {(['document', 'meter'] as Mode[]).map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => setMode(m)}
            className={`flex-1 rounded-full py-2 text-sm font-medium transition ${
              mode === m ? 'bg-white shadow text-stone-900' : 'text-stone-500'
            }`}
          >
            {m === 'document' ? 'Dokumentum' : 'Óraállás'}
          </button>
        ))}
      </div>

      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        capture="environment"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          if (file) void handleFile(file)
          e.target.value = ''
        }}
      />

      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        disabled={status === 'uploading'}
        className="flex flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-stone-300 bg-white py-16 text-stone-600 active:bg-stone-50 disabled:opacity-60"
      >
        <span className="text-4xl">📷</span>
        <span className="font-medium">
          {status === 'uploading' ? 'Feldolgozás...' : 'Fotó készítése'}
        </span>
      </button>

      {status === 'error' && (
        <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>
      )}

      {lastDocument && (
        <div className="rounded-2xl border border-stone-200 bg-white p-4">
          <p className="text-xs uppercase tracking-wide text-stone-400">{lastDocument.category}</p>
          <p className="mt-1 font-medium">{lastDocument.summary_short}</p>
          {lastDocument.action_required && (
            <p className="mt-2 text-sm text-amber-700">⚠ Teendő: {lastDocument.action_note}</p>
          )}
          <Link
            to={`/documents/${lastDocument.id}`}
            className="mt-3 inline-block text-sm font-medium text-sky-600"
          >
            Megnyitás →
          </Link>
        </div>
      )}

      {lastMeter && (
        <div className="rounded-2xl border border-stone-200 bg-white p-4">
          <p className="text-xs uppercase tracking-wide text-stone-400">{lastMeter.meter_type}</p>
          <p className="mt-1 text-2xl font-semibold">
            {lastMeter.value} {lastMeter.unit}
          </p>
          {lastMeter.ha_entity_id && (
            <p className="mt-1 text-xs text-stone-400">→ {lastMeter.ha_entity_id}</p>
          )}
        </div>
      )}
    </div>
  )
}
