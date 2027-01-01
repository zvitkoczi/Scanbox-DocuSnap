export interface Document {
  id: string
  created_at: string
  image_path: string
  thumbnail_path: string
  category: string
  summary_short: string
  summary_long: string
  raw_extracted_text: string | null
  action_required: boolean
  action_note: string | null
  action_done: boolean
  due_date: string | null
  calendar_event_created: boolean
  archived: boolean
  ai_backend_used: string | null
}

export interface Category {
  id: string
  name: string
  created_at: string
}

export type MeterType = 'electricity' | 'gas' | 'water'

export interface MeterReading {
  id: string
  created_at: string
  image_path: string
  meter_type: MeterType
  value: number
  unit: string
  confidence: number | null
  ha_entity_id: string | null
  corrected_manually: boolean
}
