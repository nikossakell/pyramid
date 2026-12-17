/**
 * Συνεδρία της κονσόλας: token με aud=admin, ΜΟΝΟ στη μνήμη και στο sessionStorage (κλείνει με την καρτέλα).
 * Ποτέ στο localStorage και ποτέ σε κλειδί `pyramid.*` (αυτά είναι του παιδιού και τα σβήνει η ανάκληση).
 * Λήξη: προειδοποίηση WARN_BEFORE_MS πριν, αυτόματη έξοδος στη λήξη και σε κάθε 401 (admin/api.ts).
 * Το κλειδί και ο κωδικός TOTP δεν αποθηκεύονται πουθενά.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { request } from '@/api/client'
import type { Role } from './copy'

export const SESSION_KEY = 'console.session'
export const WARN_BEFORE_MS = 2 * 60_000

export type AdminTokenResponse = { access_token: string; token_type: string; expires_in: number; role: Role }
type Saved = { token: string; role: Role; expiresAt: number }

function load(now: number): Saved | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY)
    if (!raw) return null
    const s = JSON.parse(raw) as Saved
    if (typeof s.token !== 'string' || (s.role !== 'pi' && s.role !== 'oncall') || !(s.expiresAt > now)) {
      sessionStorage.removeItem(SESSION_KEY)
      return null
    }
    return s
  } catch { return null }
}

/** POST /auth/staff/totp: 401 invalid_code / mfa_expired, 429 staff_locked (Retry-After). Χωρίς το token του παιδιού. */
export function verifyCode(mfaToken: string, code: string): Promise<AdminTokenResponse> {
  return request<AdminTokenResponse>('/auth/staff/totp', { method: 'POST', json: { mfa_token: mfaToken, code }, auth: false })
}

export const useConsoleSession = defineStore('console-session', () => {
  const saved = load(Date.now())
  const token = ref<string | null>(saved?.token ?? null)
  const role = ref<Role | null>(saved?.role ?? null)
  const expiresAt = ref<number | null>(saved?.expiresAt ?? null)
  const warning = ref(false)
  const ended = ref<'expired' | 'logout' | null>(null)
  let timers: ReturnType<typeof setTimeout>[] = []

  const active = computed(() => token.value !== null)
  const minutesLeft = computed(() => expiresAt.value === null ? 0 : Math.max(1, Math.ceil((expiresAt.value - Date.now()) / 60_000)))

  function clearTimers(): void {
    timers.forEach(clearTimeout)
    timers = []
  }

  function schedule(): void {
    clearTimers()
    if (expiresAt.value === null) return
    const left = expiresAt.value - Date.now()
    warning.value = left <= WARN_BEFORE_MS
    if (left > WARN_BEFORE_MS) timers.push(setTimeout(() => { warning.value = true }, left - WARN_BEFORE_MS))
    timers.push(setTimeout(() => end('expired'), Math.max(0, left)))
  }

  function start(res: AdminTokenResponse): void {
    token.value = res.access_token
    role.value = res.role
    expiresAt.value = Date.now() + res.expires_in * 1000
    ended.value = null
    try {
      sessionStorage.setItem(SESSION_KEY, JSON.stringify({ token: token.value, role: role.value, expiresAt: expiresAt.value }))
    } catch { /* χωρίς sessionStorage: μόνο στη μνήμη */ }
    schedule()
  }

  function end(reason: 'expired' | 'logout'): void {
    clearTimers()
    token.value = null
    role.value = null
    expiresAt.value = null
    warning.value = false
    ended.value = reason
    try { sessionStorage.removeItem(SESSION_KEY) } catch { /* */ }
  }

  if (saved) schedule()
  return { token, role, expiresAt, warning, ended, active, minutesLeft, start, end }
})
