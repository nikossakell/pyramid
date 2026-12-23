/**
 * Αιτήματα της κονσόλας (/api/v1/admin/*) με το token της κονσόλας (session.ts), ΟΧΙ με του παιδιού.
 * 401 → αυτόματη έξοδος. Το σύνολο των σελίδων έρχεται στο X-Total-Count. Δεν γράφει ποτέ σώμα ή token στην κονσόλα.
 */
import { API_BASE, ApiError, OFFLINE } from '@/api/client'
import { useConsoleSession } from './session'

/** A01: αυτόματη ανανέωση της λίστας. */
export const ALERTS_REFRESH_MS = 60_000

export type Page<T> = { items: T[]; total: number }

export type AlertRow = {
  id: string; participant_id: string | null; kind: string; category: string; severity: 'high' | 'medium'
  source: 'auto' | 'manual'; blocks_feedback: boolean; status: 'new' | 'in_progress' | 'closed'; note: string | null
  created_at: string; updated_at: string
  read?: boolean                      // ο λογαριασμός το άνοιξε μετά την τελευταία δραστηριότητα (όπως στο email)
  help_messages_count?: number        // μηνύματα του παιδιού (μόνο πλήθος στη λίστα)
}
export type AlertEvent = {
  event: string; from_status: string | null; to_status: string | null; at: string; actor_role: string | null; count: number | null
}
export type HelpMessage = { at: string; text: string }
export type AlertDetail = AlertRow & { events: AlertEvent[]; help_messages?: HelpMessage[] }
export type Withdrawal = { participant_id: string; withdrawn_at: string }
export type Participant = { participant_id: string; arm: string; active: boolean; enrolled_on: string; study_ended: boolean }
export type StaffMe = { label: string; role: 'pi' | 'oncall' }

type Options = { method?: 'GET' | 'POST'; json?: unknown; query?: Record<string, string | number | undefined> }

async function call<T>(path: string, opts: Options = {}): Promise<{ data: T; total: number | null }> {
  const session = useConsoleSession()
  const url = new URL(API_BASE + '/admin' + path, window.location.origin)
  for (const [k, v] of Object.entries(opts.query ?? {})) if (v !== undefined && v !== '') url.searchParams.set(k, String(v))
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (session.token) headers.Authorization = `Bearer ${session.token}`
  if (opts.json !== undefined) headers['Content-Type'] = 'application/json'
  let res: Response
  try {
    res = await fetch(url.toString(), { method: opts.method ?? 'GET', headers, credentials: 'omit', cache: 'no-store',
      body: opts.json !== undefined ? JSON.stringify(opts.json) : undefined })
  } catch {
    throw new ApiError(OFFLINE, 'offline')
  }
  const text = await res.text()
  let body: unknown = null
  try { body = text ? JSON.parse(text) : null } catch { body = null }
  if (!res.ok) {
    if (res.status === 401) session.end('expired')
    const detail = body && typeof body === 'object' && typeof (body as { detail?: unknown }).detail === 'string'
      ? (body as { detail: string }).detail : 'error'
    throw new ApiError(res.status, detail, body)
  }
  const total = res.headers.get('X-Total-Count')
  return { data: body as T, total: total !== null && /^\d+$/.test(total) ? Number(total) : null }
}

export const adminApi = {
  me: async () => (await call<StaffMe>('/me')).data,
  alerts: async (query: Options['query']): Promise<Page<AlertRow>> => {
    const { data, total } = await call<AlertRow[]>('/alerts', { query })
    return { items: data, total: total ?? data.length }
  },
  alert: async (id: string) => (await call<AlertDetail>(`/alerts/${encodeURIComponent(id)}`)).data,
  setStatus: async (id: string, status: 'in_progress' | 'closed', note?: string) =>
    (await call<AlertRow>(`/alerts/${encodeURIComponent(id)}/status`, { method: 'POST', json: note ? { status, note } : { status } })).data,
  escalate: async (id: string) => (await call<AlertRow>(`/alerts/${encodeURIComponent(id)}/escalate`, { method: 'POST' })).data,
  markUnread: async (id: string) => { await call<void>(`/alerts/${encodeURIComponent(id)}/unread`, { method: 'POST' }) },
  systemStatus: async () => (await call<Record<string, unknown>>('/system-status')).data,
  withdrawals: async () => (await call<Withdrawal[]>('/withdrawals')).data,
  participants: async () => (await call<Participant[]>('/participants')).data,
  /** Ανάκληση συγκατάθεσης (μόνο pi): διαγραφή λογαριασμού και δεδομένων· 404 not_found, 409 already_withdrawn. */
  withdraw: async (pid: string) => (await call<Withdrawal>(`/participants/${encodeURIComponent(pid)}/withdraw`, { method: 'POST' })).data,
}
