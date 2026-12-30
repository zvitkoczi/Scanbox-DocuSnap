import { useEffect, useState } from 'react'
import { api } from '../api'
import type { MeterReading, MeterType } from '../types'

const METER_LABELS: Record<MeterType, string> = {
  electricity: 'Villany',
  gas: 'Gáz',
  water: 'Víz',
}

export default function MeterHistory() {
  const [meterType, setMeterType] = useState<MeterType>('electricity')
  const [readings, setReadings] = useState<MeterReading[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    api
      .listMeterReadings(meterType)
      .then((data) => !cancelled && setReadings(data))
      .catch((err) => !cancelled && setError(String(err)))
    return () => {
      cancelled = true
    }
  }, [meterType])

  async function handleCorrect(reading: MeterReading) {
    const input = window.prompt('Helyes érték:', String(reading.value))
    if (input === null) return
    const value = Number(input.replace(',', '.'))
    if (Number.isNaN(value)) return
    try {
      const updated = await api.correctMeterReading(reading.id, value)
      setReadings((prev) => prev.map((r) => (r.id === updated.id ? updated : r)))
    } catch (err) {
      setError(String(err))
    }
  }

  return (
    <div className="mx-auto flex max-w-md flex-col gap-3">
      <div className="flex rounded-full bg-stone-200 p-1">
        {(Object.keys(METER_LABELS) as MeterType[]).map((type) => (
          <button
            key={type}
            type="button"
            onClick={() => setMeterType(type)}
            className={`flex-1 rounded-full py-2 text-sm font-medium transition ${
              meterType === type ? 'bg-white shadow text-stone-900' : 'text-stone-500'
            }`}
          >
            {METER_LABELS[type]}
          </button>
        ))}
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {readings.length === 0 && (
        <p className="text-sm text-stone-400">Még nincs rögzített leolvasás.</p>
      )}

      <ul className="flex flex-col gap-2">
        {readings.map((r) => (
          <li
            key={r.id}
            className="flex items-center justify-between rounded-2xl border border-stone-200 bg-white p-3"
          >
            <div>
              <p className="font-semibold">
                {r.value} {r.unit}
              </p>
              <p className="text-xs text-stone-400">
                {new Date(r.created_at).toLocaleString('hu-HU')}
                {r.corrected_manually && ' · kézzel javítva'}
              </p>
            </div>
            <button
              type="button"
              onClick={() => void handleCorrect(r)}
              className="text-xs font-medium text-sky-600"
            >
              Javítás
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
