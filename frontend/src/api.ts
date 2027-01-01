import type { Category, Document, MeterReading, MeterType } from './types'

// Deliberately relative (no leading slash): under Home Assistant Ingress the
// app is served from a path prefix (e.g. /api/hassio_ingress/<token>/), not
// from the domain root, so an absolute "/api/..." path would 404 by hitting
// Home Assistant's own root instead of this add-on. See vite.config.ts's
// `base: './'` for the matching fix on static asset paths.
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    throw new Error(`${res.status} ${res.statusText}: ${text}`)
  }
  return res.json() as Promise<T>
}

async function requestVoid(path: string, init?: RequestInit): Promise<void> {
  const res = await fetch(path, init)
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    throw new Error(`${res.status} ${res.statusText}: ${text}`)
  }
}

export const api = {
  listDocuments: (filters?: { category?: string; action_pending?: boolean }) => {
    const params = new URLSearchParams()
    if (filters?.category) params.set('category', filters.category)
    if (filters?.action_pending) params.set('action_pending', 'true')
    const qs = params.toString()
    return request<Document[]>(`api/documents${qs ? `?${qs}` : ''}`)
  },

  getDocument: (id: string) => request<Document>(`api/documents/${id}`),

  uploadDocument: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Document>('api/documents/upload', { method: 'POST', body: form })
  },

  setDocumentActionDone: (id: string, actionDone: boolean) =>
    request<Document>(`api/documents/${id}?action_done=${actionDone}`, { method: 'PATCH' }),

  setDocumentArchived: (id: string, archived: boolean) =>
    request<Document>(`api/documents/${id}?archived=${archived}`, { method: 'PATCH' }),

  setDocumentCategory: (id: string, category: string) =>
    request<Document>(`api/documents/${id}?category=${encodeURIComponent(category)}`, { method: 'PATCH' }),

  deleteDocument: (id: string) => requestVoid(`api/documents/${id}`, { method: 'DELETE' }),

  listCategories: () => request<Category[]>('api/categories'),

  listMeterReadings: (meterType?: MeterType) => {
    const qs = meterType ? `?meter_type=${meterType}` : ''
    return request<MeterReading[]>(`api/meters${qs}`)
  },

  uploadMeterPhoto: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<MeterReading>('api/meters/upload', { method: 'POST', body: form })
  },

  correctMeterReading: (id: string, value: number) =>
    request<MeterReading>(`api/meters/${id}?value=${value}`, { method: 'PATCH' }),
}
