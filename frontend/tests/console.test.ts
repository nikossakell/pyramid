// @vitest-environment jsdom
// Κονσόλα ερευνητών (Απόφαση 2026-12-13): βήμα κωδικού στο S02, συνεδρία μόνο σε μνήμη + sessionStorage (ποτέ
// localStorage, ποτέ `pyramid.*`), αυτόματη έξοδος σε 401 και στη λήξη με προειδοποίηση, φύλακες ρόλων, A01–A06,
// lazy chunks χωρίς ίχνος στην εφαρμογή του παιδιού.
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { defineComponent } from 'vue'
import { installDom } from './helpers/dom'

vi.mock('@/api/me', () => ({ getMe: vi.fn().mockResolvedValue({ avatar_id: 'a1' }), updateMe: vi.fn() }))
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()), listMeals: vi.fn(), listDays: vi.fn() }))
vi.mock('@/api/feedback', () => ({ getFeedbackToday: vi.fn() }))
vi.mock('@/api/cards', () => ({ listCards: vi.fn() }))
vi.mock('@/api/foods', () => ({ getFoodGroups: vi.fn() }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import LoginView from '@/views/LoginView.vue'
import ConsoleLayout from '@/admin/ConsoleLayout.vue'
import AlertsView from '@/admin/AlertsView.vue'
import AlertDetailView from '@/admin/AlertDetailView.vue'
import WithdrawalsView from '@/admin/WithdrawalsView.vue'
import { WITHDRAWALS } from '@/admin/copy'
import { ALERTS_REFRESH_MS, adminApi } from '@/admin/api'
import { consoleGuard } from '@/admin/guard'
import { SESSION_KEY, WARN_BEFORE_MS, useConsoleSession } from '@/admin/session'
import { STAFF_CODE_EXPIRED, STAFF_CODE_KEY_OK, STAFF_CODE_STEP, STAFF_CODE_WRONG } from '@/lib/copy'

const SRC = resolve(__dirname, '../src')
const Stub = defineComponent({ template: '<div />' })
type Reply = { status: number; body?: unknown; headers?: Record<string, string> }
const calls: { url: string; method: string; headers: Record<string, string>; body: unknown }[] = []
let replies: ((url: string, method: string) => Reply | undefined)[] = []

function reply(match: string, r: Reply, method = 'GET'): void {
  replies.push((url, m) => (url.includes(match) && m === method ? r : undefined))
}

beforeEach(() => {
  installDom()
  localStorage.clear()
  sessionStorage.clear()
  setActivePinia(createPinia())
  calls.length = 0
  replies = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? 'GET'
    calls.push({ url, method, headers: (init.headers ?? {}) as Record<string, string>, body: init.body ? JSON.parse(String(init.body)) : null })
    const r = [...replies].reverse().map((f) => f(url, method)).find(Boolean) ?? { status: 404, body: { detail: 'not_found' } }
    return new Response(r.body === undefined ? null : JSON.stringify(r.body), { status: r.status, headers: r.headers })
  }))
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

function makeRouter(): Router {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/login', name: 'login', component: Stub },
      { path: '/today', name: 'today', component: Stub },
      { path: '/onboarding', name: 'onboarding', component: Stub },
      { path: '/admin/alerts', name: 'console-alerts', component: Stub },
      { path: '/admin/alerts/:id', name: 'console-alert', component: Stub },
      { path: '/admin/system', name: 'console-system', component: Stub },
      { path: '/admin/withdrawals', name: 'console-withdrawals', component: Stub },
    ],
  })
}

async function mountWith(component: object, path = '/login') {
  const router = makeRouter()
  await router.push(path)
  const w = mount(component, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return { w, router }
}

const STAFF_TOKEN = { access_token: 'admin.jwt', token_type: 'bearer', expires_in: 1800, role: 'oncall' }
const startSession = (role: 'pi' | 'oncall' = 'pi', expiresIn = 1800) =>
  useConsoleSession().start({ ...STAFF_TOKEN, role, expires_in: expiresIn })

function storageKeys(s: Storage): string[] {
  return Array.from({ length: s.length }, (_, i) => s.key(i) as string)
}

// ---------- S02: βήμα κωδικού ----------

describe('S02 με κλειδί προσωπικού', () => {
  async function toCodeStep() {
    reply('/auth/login', { status: 200, body: { mfa_required: true, mfa_token: 'mfa.jwt', expires_in: 300 } }, 'POST')
    const m = await mountWith(LoginView)
    const key = m.w.find('#access-key')
    await key.setValue('ABCD EFGH JKMN PQRS TVWX YZ01 2345')
    await m.w.find('form').trigger('submit')
    await flushPromises()
    return m
  }

  it('το βήμα κωδικού ανοίγει στην ίδια οθόνη, με αριθμητικό πληκτρολόγιο και one-time-code', async () => {
    const { w } = await toCodeStep()
    const input = w.find('#staff-code')
    expect(input.exists()).toBe(true)
    expect(input.attributes('inputmode')).toBe('numeric')
    expect(input.attributes('autocomplete')).toBe('one-time-code')
    expect(w.find('#access-key').exists()).toBe(false)
    expect(storageKeys(localStorage).filter((k) => k.startsWith('pyramid.token'))).toEqual([])   // καμία συνεδρία παιδιού
  })

  it('ξεχωριστό πάνελ: «Το κλειδί είναι σωστό», «Βήμα 2 από 2», 6 κουτιά, χρόνος· η φόρμα κλειδιού φεύγει', async () => {
    const { w } = await toCodeStep()
    const panel = w.find('[data-test="code-panel"]')
    expect(panel.exists()).toBe(true)
    expect(panel.classes()).toContain('codecard')
    expect(panel.text()).toContain(STAFF_CODE_KEY_OK)
    expect(panel.text()).toContain(STAFF_CODE_STEP)
    expect(panel.text()).toContain('Χρόνος για τον κωδικό: 5:00')
    expect(w.findAll('[data-test="otp-box"]')).toHaveLength(6)
    expect(w.find('.formcard').exists()).toBe(false)
    expect(document.activeElement?.id).toBe('staff-code')                // εστίαση στον κωδικό
  })

  it('μόνο ψηφία στα κουτιά· αυτόματη υποβολή στα 6 ψηφία, μία φορά', async () => {
    const { w, router } = await toCodeStep()
    reply('/auth/staff/totp', { status: 200, body: STAFF_TOKEN }, 'POST')
    await w.find('#staff-code').setValue('12a 3')
    expect(w.findAll('[data-test="otp-box"]').map((b) => b.text())).toEqual(['1', '2', '3', '', '', ''])
    expect(calls.some((c) => c.url.includes('/auth/staff/totp'))).toBe(false)
    await w.find('#staff-code').setValue('123-456')                        // επικόλληση με παύλα
    await flushPromises()
    expect(calls.filter((c) => c.url.includes('/auth/staff/totp')).map((c) => c.body)).toEqual([{ mfa_token: 'mfa.jwt', code: '123456' }])
    expect(router.currentRoute.value.name).toBe('console-alerts')
  })

  it('επιτυχία: token μόνο στο sessionStorage (όχι localStorage, όχι pyramid.*) και μετάβαση στο A01', async () => {
    const { w, router } = await toCodeStep()
    reply('/auth/staff/totp', { status: 200, body: STAFF_TOKEN }, 'POST')
    await w.find('#staff-code').setValue('123456')
    await w.find('form').trigger('submit')
    await flushPromises()
    const totp = calls.find((c) => c.url.includes('/auth/staff/totp'))!
    expect(totp.body).toEqual({ mfa_token: 'mfa.jwt', code: '123456' })
    expect(totp.headers.Authorization).toBeUndefined()
    expect(router.currentRoute.value.name).toBe('console-alerts')
    expect(JSON.parse(sessionStorage.getItem(SESSION_KEY)!)).toMatchObject({ token: 'admin.jwt', role: 'oncall' })
    expect(JSON.stringify({ ...localStorage })).not.toContain('admin.jwt')
    expect(storageKeys(sessionStorage).some((k) => k.startsWith('pyramid.'))).toBe(false)
    expect(storageKeys(localStorage).some((k) => k.startsWith('pyramid.token'))).toBe(false)
  })

  it('λάθος κωδικός: μήνυμα, το βήμα μένει', async () => {
    const { w } = await toCodeStep()
    reply('/auth/staff/totp', { status: 401, body: { detail: 'invalid_code' } }, 'POST')
    await w.find('#staff-code').setValue('000000')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.text()).toContain(STAFF_CODE_WRONG)
    expect(w.find('#staff-code').exists()).toBe(true)
  })

  it('κλείδωμα (429): μήνυμα με λεπτά, το πεδίο απενεργοποιείται', async () => {
    const { w } = await toCodeStep()
    reply('/auth/staff/totp', { status: 429, body: { detail: 'staff_locked' }, headers: { 'Retry-After': '900' } }, 'POST')
    await w.find('#staff-code').setValue('000000')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.text()).toContain('15 λεπτά')
    expect((w.find('#staff-code').element as HTMLInputElement).disabled).toBe(true)
  })

  it('έληξε το βήμα (401 mfa_expired): πίσω στο κλειδί με μήνυμα', async () => {
    const { w } = await toCodeStep()
    reply('/auth/staff/totp', { status: 401, body: { detail: 'mfa_expired' } }, 'POST')
    await w.find('#staff-code').setValue('123456')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.find('#staff-code').exists()).toBe(false)
    expect(w.find('#access-key').exists()).toBe(true)
    expect(w.text()).toContain(STAFF_CODE_EXPIRED)
  })

  it('έληξε το βήμα (5 λεπτά χωρίς κωδικό): πίσω στο κλειδί', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const { w } = await toCodeStep()
    vi.advanceTimersByTime(300_000)
    await flushPromises()
    expect(w.find('#access-key').exists()).toBe(true)
    expect(w.text()).toContain(STAFF_CODE_EXPIRED)
  })

  it('κλειδί παιδιού: καμία αλλαγή στη ροή (συνεδρία παιδιού, καμία συνεδρία κονσόλας)', async () => {
    reply('/auth/login', { status: 200, body: { access_token: 'h.eyJzdWIiOiJwLTEifQ.s', token_type: 'bearer', expires_in: 3600 } }, 'POST')
    const { w, router } = await mountWith(LoginView)
    await w.find('#access-key').setValue('ABCD-EFGH-JKMN')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('today')
    expect(localStorage.getItem('pyramid.token')).toBe('h.eyJzdWIiOiJwLTEifQ.s')
    expect(sessionStorage.getItem(SESSION_KEY)).toBeNull()
  })
})

// ---------- συνεδρία ----------

describe('συνεδρία κονσόλας', () => {
  it('επαναφορά από το sessionStorage· ληγμένη συνεδρία σβήνεται', () => {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({ token: 't', role: 'pi', expiresAt: Date.now() + 60_000 }))
    expect(useConsoleSession().active).toBe(true)
    setActivePinia(createPinia())
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({ token: 't', role: 'pi', expiresAt: Date.now() - 1 }))
    expect(useConsoleSession().active).toBe(false)
    expect(sessionStorage.getItem(SESSION_KEY)).toBeNull()
  })

  it('προειδοποίηση πριν τη λήξη και αυτόματη έξοδος στη λήξη', () => {
    vi.useFakeTimers()
    startSession('pi', 600)
    const s = useConsoleSession()
    vi.advanceTimersByTime(600_000 - WARN_BEFORE_MS - 1)
    expect(s.warning).toBe(false)
    vi.advanceTimersByTime(2)
    expect(s.warning).toBe(true)
    vi.advanceTimersByTime(WARN_BEFORE_MS)
    expect(s.active).toBe(false)
    expect(s.ended).toBe('expired')
    expect(sessionStorage.getItem(SESSION_KEY)).toBeNull()
  })

  it('401 σε αίτημα κονσόλας → έξοδος· τα αιτήματα έχουν το token της κονσόλας, όχι του παιδιού', async () => {
    localStorage.setItem('pyramid.token', 'child.jwt')
    startSession('oncall')
    reply('/admin/alerts', { status: 200, body: [], headers: { 'X-Total-Count': '0' } })
    await adminApi.alerts({ limit: 50 })
    expect(calls[0].headers.Authorization).toBe('Bearer admin.jwt')
    reply('/admin/alerts', { status: 401, body: { detail: 'invalid_token' } })
    await expect(adminApi.alerts({})).rejects.toMatchObject({ status: 401 })
    expect(useConsoleSession().active).toBe(false)
    expect(localStorage.getItem('pyramid.token')).toBe('child.jwt')          // η συνεδρία του παιδιού δεν αγγίζεται
  })

  it('Έξοδος: σβήνει μνήμη και sessionStorage και γυρίζει στο S02', async () => {
    startSession('pi')
    reply('/admin/me', { status: 200, body: { label: 'pi-1', role: 'pi' } })
    const { w, router } = await mountWith(ConsoleLayout, '/admin/alerts')
    await w.findAll('button').find((b) => b.text() === 'Έξοδος')!.trigger('click')
    await flushPromises()
    expect(sessionStorage.getItem(SESSION_KEY)).toBeNull()
    expect(router.currentRoute.value.name).toBe('login')
  })
})

// ---------- φύλακες και πλοήγηση ανά ρόλο ----------

describe('ρόλοι', () => {
  it('χωρίς συνεδρία → S02· oncall δεν ανοίγει ανακλήσεις', () => {
    const none = { active: false, role: null }
    const oncall = { active: true, role: 'oncall' as const }
    const pi = { active: true, role: 'pi' as const }
    expect(consoleGuard({ name: 'console-alerts' }, none)).toEqual({ name: 'login' })
    for (const name of ['console-alerts', 'console-alert', 'console-system']) expect(consoleGuard({ name }, oncall)).toBe(true)
    for (const name of ['console-withdrawals']) {
      expect(consoleGuard({ name }, oncall)).toEqual({ name: 'console-alerts' })
      expect(consoleGuard({ name }, pi)).toBe(true)
    }
  })

  it.each([['oncall', ['Ειδοποιήσεις', 'Κατάσταση συστήματος']],
    ['pi', ['Ειδοποιήσεις', 'Κατάσταση συστήματος', 'Ανακλήσεις']]] as const)(
    'πλοήγηση για %s', async (role, links) => {
      startSession(role)
      reply('/admin/me', { status: 200, body: { label: `${role}-1`, role } })
      const { w } = await mountWith(ConsoleLayout, '/admin/alerts')
      expect(w.findAll('nav a').map((a) => a.text())).toEqual(links)
      expect(w.find('[data-test="who"]').text()).toContain(`${role}-1`)
    })

  it('προειδοποίηση λήξης στο κέλυφος', async () => {
    startSession('pi', 60)
    reply('/admin/me', { status: 200, body: { label: 'pi-1', role: 'pi' } })
    const { w } = await mountWith(ConsoleLayout, '/admin/alerts')
    expect(w.find('[data-test="expiry-warning"]').text()).toContain('ένα λεπτό')
  })
})

// ---------- A01, A02 ----------

const ALERT = {
  id: 'a-1', participant_id: '11111111-2222-3333-4444-555555555555', kind: 'safety', category: 'weight_control',
  severity: 'medium', source: 'auto', blocks_feedback: false, status: 'new', note: null,
  created_at: '2026-12-13T08:00:00Z', updated_at: '2026-12-13T08:00:00Z',
}

describe('A01 Ειδοποιήσεις', () => {
  it('πίνακας με κωδικό + κατηγορία, φίλτρα στο query, σελίδες, ανανέωση κάθε 60 s', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
    startSession('oncall')
    reply('/admin/alerts', { status: 200, body: [ALERT], headers: { 'X-Total-Count': '1' } })
    const { w } = await mountWith(AlertsView, '/admin/alerts')
    const row = w.find('[data-test="alert-row"]')
    expect(row.text()).toContain(ALERT.participant_id)
    expect(row.text()).toContain('Έλεγχος βάρους')
    expect(row.text()).toContain('Μεσαία')
    expect(w.find('[data-test="range"]').text()).toBe('1–1 από 1')
    await w.find('[data-test="f-severity"]').setValue('high')
    await flushPromises()
    const last = new URL(calls.at(-1)!.url)
    expect(last.searchParams.get('severity')).toBe('high')
    expect(last.searchParams.get('limit')).toBe('50')
    const before = calls.length
    vi.advanceTimersByTime(ALERTS_REFRESH_MS)
    await flushPromises()
    expect(calls.length).toBe(before + 1)
    w.unmount()
    vi.advanceTimersByTime(ALERTS_REFRESH_MS)
    expect(calls.length).toBe(before + 1)                         // σταματά όταν φύγει η οθόνη
  })
})

describe('A02 Λεπτομέρεια', () => {
  const detail = {
    ...ALERT,
    events: [
      { event: 'created', from_status: null, to_status: 'new', at: '2026-12-13T08:00:00Z', actor_role: 'system', count: null },
      { event: 'repeat_signal', from_status: null, to_status: null, at: '2026-12-13T09:00:00Z', actor_role: 'system', count: 2 },
      { event: 'status_changed', from_status: 'new', to_status: 'in_progress', at: '2026-12-13T10:00:00Z', actor_role: 'oncall', count: null },
    ],
  }

  it('χρονολόγιο με ρόλο μόνο· «Ανέλαβα» με σημείωση, «Κλείσιμο», κλιμάκωση για μεσαία', async () => {
    startSession('oncall')
    reply('/admin/alerts/a-1', { status: 200, body: detail })
    const { w } = await mountWith(AlertDetailView, '/admin/alerts/a-1')
    const events = w.findAll('[data-test="event"]').map((e) => e.text())
    expect(events[1]).toContain('2ο σήμα')
    expect(events[2]).toContain('Εφημερία')
    expect(events.join(' ')).not.toMatch(/label|staff/i)
    reply('/admin/alerts/a-1/status', { status: 200, body: { ...ALERT, status: 'in_progress' } }, 'POST')
    await w.find('textarea').setValue('ενημερώθηκε ο παιδίατρος')
    await w.findAll('button').find((b) => b.text() === 'Ανέλαβα')!.trigger('click')
    await flushPromises()
    expect(calls.find((c) => c.method === 'POST')!.body).toEqual({ status: 'in_progress', note: 'ενημερώθηκε ο παιδίατρος' })
    reply('/admin/alerts/a-1/escalate', { status: 200, body: { ...ALERT, blocks_feedback: true } }, 'POST')
    await w.findAll('button').find((b) => b.text().startsWith('Κλιμάκωση'))!.trigger('click')
    await flushPromises()
    expect(calls.some((c) => c.method === 'POST' && c.url.endsWith('/escalate'))).toBe(true)
    await w.findAll('button').find((b) => b.text() === 'Κλείσιμο')!.trigger('click')
    await flushPromises()
    expect(calls.filter((c) => c.method === 'POST' && c.url.endsWith('/status')).at(-1)!.body).toEqual({ status: 'closed' })
  })

  it('υψηλή προτεραιότητα: χωρίς κουμπί κλιμάκωσης (κρατά ήδη την ανατροφοδότηση)', async () => {
    startSession('oncall')
    reply('/admin/alerts/a-1', { status: 200, body: { ...detail, severity: 'high', blocks_feedback: true } })
    const { w } = await mountWith(AlertDetailView, '/admin/alerts/a-1')
    expect(w.findAll('button').some((b) => b.text().startsWith('Κλιμάκωση'))).toBe(false)
  })
})

describe('Αναγνωσμένες / μη αναγνωσμένες και μηνύματα του παιδιού (2026-12-14)', () => {
  it('A01: μη αναγνωσμένη έντονη με πλήθος, αναγνωσμένη αχνή· σήμα «Μήνυμα παιδιού» χωρίς κείμενο', async () => {
    startSession('pi')
    reply('/admin/alerts', { status: 200, headers: { 'X-Total-Count': '2' }, body: [
      { ...ALERT, id: 'a-1', read: false, help_messages_count: 1 }, { ...ALERT, id: 'a-2', read: true, help_messages_count: 0 }] })
    const { w } = await mountWith(AlertsView, '/admin/alerts')
    const [r1, r2] = w.findAll('[data-test="alert-row"]')
    expect(r1.classes()).toContain('is-unread')
    expect(r2.classes()).toContain('is-read')
    expect(r1.find('[data-test="msg-badge"]').exists()).toBe(true)
    expect(r2.find('[data-test="msg-badge"]').exists()).toBe(false)
    expect(w.find('[data-test="unread-count"]').text()).toBe('1 μη αναγνωσμένη')
  })

  it('A02: τα μηνύματα του παιδιού πρώτα· «Σήμανση ως μη αναγνωσμένη» → POST /unread και πίσω στη λίστα', async () => {
    startSession('pi')
    reply('/admin/alerts/a-1', { status: 200, body: { ...ALERT, severity: 'high', read: true, events: [],
      help_messages: [{ at: '2026-12-13T08:05:00Z', text: 'ντρέπομαι να το πω' }] } })
    reply('/admin/alerts/a-1/unread', { status: 204 }, 'POST')
    const { w, router } = await mountWith(AlertDetailView, '/admin/alerts/a-1')
    expect(w.findAll('[data-test="help-message"]').map((m) => m.text())[0]).toContain('ντρέπομαι να το πω')
    await w.find('[data-test="mark-unread"]').trigger('click')
    await flushPromises()
    expect(calls.some((c) => c.method === 'POST' && c.url.endsWith('/alerts/a-1/unread'))).toBe(true)
    expect(router.currentRoute.value.name).toBe('console-alerts')
  })

  it('η κονσόλα είναι responsive: χωρίς ελάχιστο πλάτος υπολογιστή, πίνακες ως κάρτες στο κινητό', () => {
    const css = readFileSync(resolve(SRC, 'admin/console.css'), 'utf8')
    expect(css).not.toMatch(/min-width:\s*1024px/)
    expect(css).toMatch(/@media \(max-width: 719\.98px\)[\s\S]*table\.rtable thead \{ display: none; \}/)
    for (const f of ['AlertsView.vue', 'WithdrawalsView.vue', 'SystemStatusView.vue']) {
      expect(readFileSync(resolve(SRC, 'admin', f), 'utf8'), f).toContain('class="rtable')
    }
    const layout = readFileSync(resolve(SRC, 'admin/ConsoleLayout.vue'), 'utf8')
    expect(layout.match(/\.nav__link--on \{[^}]*\}/)![0]).not.toContain('font-weight')   // ίδιο πλάτος όταν επιλέγεται
    expect(layout).toMatch(/scroll-snap-type: x mandatory/)                                 // κινητό: μία γραμμή με κύλιση
    expect(layout).toMatch(/\.nav__link \{[^}]*scroll-snap-align: center/)
    expect(layout).toContain('centerActive')                                                 // το επιλεγμένο στο κέντρο
  })
})

describe('A06 Ανακλήσεις: χειροκίνητη διαγραφή από τον/την υπεύθυνο/η έρευνας (2026-12-22)', () => {
  const PID = '3f2b8c1e-5a4d-4e8f-9b7a-1c2d3e4f5a6b'
  async function open() {
    startSession('pi')
    reply('/admin/withdrawals', { status: 200, body: [] })
    reply('/admin/participants', { status: 200, body: [{ participant_id: PID, arm: 'intervention', active: true, enrolled_on: '2026-11-02', study_ended: false }] })
    return mountWith(WithdrawalsView, '/admin/withdrawals')
  }

  it('το κουμπί ενεργό μόνο με έγκυρο κωδικό και επιβεβαίωση αιτήματος· οι κωδικοί προτείνονται από τη λίστα', async () => {
    const { w } = await open()
    const submit = () => w.find('[data-test="withdraw-submit"]').element as HTMLButtonElement
    expect(w.findAll('#withdraw-codes option').map((o) => o.attributes('value'))).toEqual([PID])
    expect(submit().disabled).toBe(true)
    await w.find('[data-test="withdraw-code"]').setValue('not-a-code')
    await w.find('[data-test="withdraw-ack"]').setValue(true)
    expect(submit().disabled).toBe(true)
    await w.find('[data-test="withdraw-code"]').setValue(`  ${PID.toUpperCase()} `)
    expect(submit().disabled).toBe(false)
    await w.find('[data-test="withdraw-ack"]').setValue(false)
    expect(submit().disabled).toBe(true)
  })

  it('«Άκυρο» στην τελική επιβεβαίωση: κανένα αίτημα', async () => {
    const { w } = await open()
    vi.stubGlobal('confirm', () => false)
    await w.find('[data-test="withdraw-code"]').setValue(PID)
    await w.find('[data-test="withdraw-ack"]').setValue(true)
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
  })

  it('επιβεβαίωση → POST /participants/{id}/withdraw, μήνυμα, ο κωδικός στο ιστορικό', async () => {
    const { w } = await open()
    let asked = ''
    vi.stubGlobal('confirm', (msg: string) => { asked = msg; return true })
    reply('/withdraw', { status: 200, body: { participant_id: PID, withdrawn_at: '2026-12-22T10:00:00Z' } }, 'POST')
    reply('/admin/withdrawals', { status: 200, body: [{ participant_id: PID, withdrawn_at: '2026-12-22T10:00:00Z' }] })
    reply('/admin/participants', { status: 200, body: [] })
    await w.find('[data-test="withdraw-code"]').setValue(PID)
    await w.find('[data-test="withdraw-ack"]').setValue(true)
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(asked).toContain(PID)
    expect(calls.filter((c) => c.method === 'POST').map((c) => c.url.replace(/^.*\/api\/v1/, ''))).toEqual([`/admin/participants/${PID}/withdraw`])
    expect(w.find('[data-test="withdraw-done"]').text()).toBe(WITHDRAWALS.done)
    expect(w.findAll('[data-test="withdrawal"]')).toHaveLength(1)
    expect((w.find('[data-test="withdraw-code"]').element as HTMLInputElement).value).toBe('')
  })

  it.each([[404, 'not_found', WITHDRAWALS.notFound], [409, 'already_withdrawn', WITHDRAWALS.already], [500, 'error', WITHDRAWALS.failed]])(
    '%i: μήνυμα σφάλματος', async (status, detail, text) => {
      const { w } = await open()
      vi.stubGlobal('confirm', () => true)
      reply('/withdraw', { status, body: { detail } }, 'POST')
      await w.find('[data-test="withdraw-code"]').setValue(PID)
      await w.find('[data-test="withdraw-ack"]').setValue(true)
      await w.find('form').trigger('submit')
      await flushPromises()
      expect(w.find('[role="alert"]').text()).toBe(text)
      expect(w.find('[data-test="withdraw-done"]').exists()).toBe(false)
    })
})

// ---------- κανένα ίχνος στην εφαρμογή του παιδιού ----------

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((f) => {
    const p = join(dir, f)
    return statSync(p).isDirectory() ? files(p) : /\.(ts|vue|js)$/.test(f) ? [p] : []
  })
}

describe('διαχωρισμός από την εφαρμογή του παιδιού', () => {
  it('ο κώδικας της κονσόλας φορτώνεται μόνο δυναμικά (lazy chunks)', () => {
    for (const f of files(SRC).filter((p) => !p.startsWith(join(SRC, 'admin')))) {
      const text = readFileSync(f, 'utf-8')
      expect(text, relative(SRC, f)).not.toMatch(/^\s*import\s[^(]*['"]@\/admin\//m)              // κανένα στατικό import
      expect(text, relative(SRC, f)).not.toMatch(/from\s+['"]\.\.?\/admin\//)
    }
  })

  it('κανένα κείμενο ή σύνδεσμος της κονσόλας στις οθόνες του παιδιού', () => {
    for (const f of files(SRC).filter((p) => !p.startsWith(join(SRC, 'admin')) && !p.endsWith(join('router', 'index.ts')))) {
      const text = readFileSync(f, 'utf-8')
      expect(text, relative(SRC, f)).not.toMatch(/['"`]\/admin|Ειδοποιήσεις|Κονσόλα|κονσόλα ερευνητών/)
    }
  })

  it('η συνεδρία της κονσόλας δεν χρησιμοποιεί localStorage ούτε κλειδιά pyramid.*', () => {
    const text = files(join(SRC, 'admin')).map((f) => readFileSync(f, 'utf-8')).join('\n')
      .replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '')                       // χωρίς σχόλια
    expect(text).not.toMatch(/localStorage\s*[.[]/)
    expect(text).not.toMatch(/['"`]pyramid\./)
  })
})
