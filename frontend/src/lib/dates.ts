/**
 * Ημερομηνίες και ώρα της εφαρμογής (Απόφαση 2026-12-17). Η «ημέρα» ορίζεται ΟΠΩΣ στο backend: ημερομηνία στη ζώνη
 * APP_TIMEZONE (Europe/Athens) με το ρολόι του server, όχι με τη ζώνη ή την ώρα της συσκευής. Έτσι frontend, backend
 * και βάση (eaten_on, day: DATE στη ζώνη της εφαρμογής) λένε το ίδιο «σήμερα», ακόμα κι αν το κινητό έχει άλλη ζώνη ή
 * λάθος ώρα.
 *
 * syncClock() (App.vue, στην εκκίνηση και όταν η εφαρμογή ξαναγίνεται ορατή) διαβάζει το GET /clock: ζώνη και απόκλιση
 * του ρολογιού της συσκευής από τον server. Η ζώνη μένει στο localStorage για εκτός σύνδεσης· η απόκλιση μόνο στη μνήμη.
 * Μορφή ημερομηνιών: YYYY-MM-DD. Η αριθμητική ημερομηνιών γίνεται σε UTC (καμία επίδραση θερινής ώρας).
 */
import { api } from '@/api/client'

export const DEFAULT_TIMEZONE = 'Europe/Athens'
const TZ_KEY = 'pyramid.app_timezone'

function savedZone(): string {
  try { return localStorage.getItem(TZ_KEY) || DEFAULT_TIMEZONE } catch { return DEFAULT_TIMEZONE }
}

let appTimeZone = savedZone()
let skewMs = 0                      // ώρα server − ώρα συσκευής

export type Clock = { timezone: string; now: string; today: string }

/** Ρυθμίζει τη ζώνη και την απόκλιση από μια απάντηση του GET /clock (sentAt/receivedAt: Date.now() γύρω από το αίτημα). */
export function setAppClock(c: Pick<Clock, 'timezone' | 'now'>, sentAt = Date.now(), receivedAt = sentAt): void {
  try { new Intl.DateTimeFormat('en-CA', { timeZone: c.timezone }) } catch { return }       // άγνωστη ζώνη: αγνοείται
  appTimeZone = c.timezone
  const server = Date.parse(c.now)
  if (!Number.isNaN(server)) skewMs = server - (sentAt + receivedAt) / 2
  try { localStorage.setItem(TZ_KEY, appTimeZone) } catch { /* ignore */ }
}

export async function syncClock(): Promise<void> {
  const sentAt = Date.now()
  try {
    const c = await api.get<Clock>('/clock')
    setAppClock(c, sentAt, Date.now())
  } catch { /* εκτός σύνδεσης: μένουν η αποθηκευμένη ζώνη και η τελευταία απόκλιση */ }
}

export const appZone = (): string => appTimeZone
/** «Τώρα» με το ρολόι του server (όσο το ξέρουμε). */
export const appNow = (): Date => new Date(Date.now() + skewMs)

function parts(d: Date): { y: number; m: number; d: number; h: number } {
  const f = new Intl.DateTimeFormat('en-CA', { timeZone: appTimeZone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' })
  const p = Object.fromEntries(f.formatToParts(d).map((x) => [x.type, x.value]))
  return { y: Number(p.year), m: Number(p.month), d: Number(p.day), h: Number(p.hour) % 24 }
}

const iso = (y: number, m: number, d: number): string => `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`

/** Η ημερομηνία μιας στιγμής στη ζώνη της εφαρμογής. */
export function toIsoDate(d: Date): string {
  const p = parts(d)
  return iso(p.y, p.m, p.d)
}
export const todayIso = (): string => toIsoDate(appNow())
/** Ώρα (0-23) στη ζώνη της εφαρμογής: χαιρετισμός, προεπιλεγμένο γεύμα. */
export const appHour = (now: Date = appNow()): number => parts(now).h

function utc(isoDate: string): Date {
  const [y, m, d] = isoDate.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d))
}

export function addDays(isoDate: string, n: number): string {
  const dt = utc(isoDate)
  dt.setUTCDate(dt.getUTCDate() + n)
  return iso(dt.getUTCFullYear(), dt.getUTCMonth() + 1, dt.getUTCDate())
}

/** Δευτέρα της εβδομάδας που περιέχει την ημερομηνία. */
export function weekStart(isoDate: string): string {
  const offset = (utc(isoDate).getUTCDay() + 6) % 7      // Δευτέρα = 0
  return addDays(isoDate, -offset)
}

export const WEEKDAY_LETTERS = ['Δ', 'Τ', 'Τ', 'Π', 'Π', 'Σ', 'Κ']
export const WEEKDAY_NAMES = ['Δευτέρα', 'Τρίτη', 'Τετάρτη', 'Πέμπτη', 'Παρασκευή', 'Σάββατο', 'Κυριακή']

/** «Καλημέρα!» μέχρι το μεσημέρι (ώρα Ελλάδας), μετά «Καλησπέρα!». */
export function greeting(now: Date = appNow()): string {
  return appHour(now) < 12 ? 'Καλημέρα!' : 'Καλησπέρα!'
}

/** Όνομα ημέρας («Δευτέρα») μιας ημερομηνίας. */
export function weekdayName(isoDate: string): string {
  return WEEKDAY_NAMES[(utc(isoDate).getUTCDay() + 6) % 7]
}

/** Σύντομη ελληνική ημερομηνία για το S12 («Τρίτη 12 Νοεμβρίου»). */
export function longDate(isoDate: string): string {
  return utc(isoDate).toLocaleDateString('el-GR', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' })
}

/** Ημέρα και μήνας («12 Νοε»). */
export function shortDate(isoDate: string): string {
  return utc(isoDate).toLocaleDateString('el-GR', { day: 'numeric', month: 'short', timeZone: 'UTC' })
}
