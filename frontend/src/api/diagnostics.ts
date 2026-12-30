// GET /diagnostics — μόνο στην ανάπτυξη (DIAGNOSTICS=true στον server· αλλιώς 404). Κατάσταση ανά κομμάτι.
import { api } from './client'

export type StageStatus = 'passed' | 'rejected' | 'error' | 'ok' | 'skipped'
export type Stage = { stage: string; status: StageStatus; ms: number; detail?: string; model?: string | null }
export type StageDiagnostics = { stages: Stage[]; unavailable?: string[] }
export type FeedbackDiagnostics = { mode?: 'approved' | 'live'; llm: 'configured' | 'not_configured'; messages: { source: string | null; reason: string | null }[] }

export type Diagnostics = {
  environment: string
  env_overrides: string[]
  database: 'ok' | 'unavailable'
  foods: number
  photo: {
    available: boolean
    unavailable_reasons: string[]
    content_filter: string
    recognizer_mode: string
    recognizer_fallback: boolean
    components: Record<string, 'real' | 'missing'>
    recognizer_ready: boolean
    recognizer_loaded: boolean
    recognizer_model: string | null
  }
  llm: { status: 'ok' | 'unavailable' | 'not_configured'; model: string | null; timeout_s: number }
  ask?: { state: 'disabled' | 'not_loaded' | 'ready' | 'failed'; failure?: string | null; allow_draft?: boolean; index_present?: boolean }
}

export const getDiagnostics = () => api.get<Diagnostics>('/diagnostics')
