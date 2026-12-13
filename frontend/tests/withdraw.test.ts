// @vitest-environment jsdom
// Ανάκληση συγκατάθεσης και διαγραφή λογαριασμού (Απόφαση 2026-12-13): δύο βήματα στο ίδιο πλαίσιο, σφάλματα
// (key_mismatch, κλείδωμα 429, εκτός σύνδεσης) και καθάρισμα ΟΛΩΝ των δεδομένων της συσκευής μετά την επιτυχία.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'
import { ApiError } from '@/api/client'

const api = vi.hoisted(() => ({ withdraw: vi.fn() }))
vi.mock('@/api/me', () => ({ withdraw: api.withdraw, getMe: vi.fn(), updateMe: vi.fn() }))
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()), listMeals: vi.fn(), listDays: vi.fn() }))
vi.mock('@/api/feedback', () => ({ getFeedbackToday: vi.fn() }))
vi.mock('@/api/cards', () => ({ listCards: vi.fn() }))
vi.mock('@/api/foods', () => ({ getFoodGroups: vi.fn() }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import WithdrawDialog from '@/components/modals/WithdrawDialog.vue'
import { isValidAccessKey, normalizeAccessKey } from '@/lib/accessKey'
import { WITHDRAW_CONFIRM_COPY, WITHDRAW_CONFIRM_TITLE, WITHDRAW_KEY_MISMATCH_COPY, WITHDRAW_OFFLINE_COPY } from '@/lib/copy'
import { useAuthStore } from '@/stores/auth'
import { useQueueStore } from '@/stores/queue'
import { useUiStore } from '@/stores/ui'

const KEY = 'abcd-efgh-jkmn'
const b64 = (o: object) => btoa(JSON.stringify(o)).replace(/=+$/, '')
const TOKEN = `h.${b64({ sub: 'p-1', tv: 0, exp: 9999999999 })}.s`

function seedDevice(): void {
  localStorage.setItem('pyramid.token', TOKEN)
  localStorage.setItem('pyramid.token_expires_at', String(Date.now() + 3_600_000))
  localStorage.setItem('pyramid.onboarded', '1')
  localStorage.setItem('pyramid.queue.owner', 'p-1')
  localStorage.setItem('pyramid.queue.v1', JSON.stringify([{ id: 'q', body: { client_meal_id: 'q' }, names: [], groups: [], state: 'pending' }]))
  localStorage.setItem('pyramid.cache.v1', JSON.stringify({ savedOn: '2026-12-13', meals: [], days: [], groups: [], cards: [] }))
  localStorage.setItem('pyramid.prefs', JSON.stringify({ theme: 'dark' }))
  localStorage.setItem('pyramid.favourite_food', 'παστίτσιο')
  localStorage.setItem('pyramid.camera_intro_seen', '1')
  localStorage.setItem('other.app', 'keep')                    // ό,τι δεν είναι της εφαρμογής μένει
}

const dialog = () => document.querySelector('[role="alertdialog"]') as HTMLElement
const button = (text: string) => [...dialog().querySelectorAll('button')].find((b) => b.textContent?.trim() === text) as HTMLButtonElement
const input = () => dialog().querySelector('#access-key') as HTMLInputElement
const frame = () => new Promise((r) => requestAnimationFrame(() => r(null)))

async function open() {
  const w = mount(WithdrawDialog, { props: { open: false }, attachTo: document.body })
  await w.setProps({ open: true })
  await flushPromises()
  return w
}
async function toStep2() {
  const w = await open()
  await frame()                                               // η αρχική εστίαση του πλαισίου (ένα frame)
  button('Ναι').click()
  await flushPromises()
  return w
}
async function typeKey(value: string) {
  input().value = value
  input().dispatchEvent(new Event('input'))
  await flushPromises()
}

beforeEach(() => {
  installDom()
  localStorage.clear()
  seedDevice()
  setActivePinia(createPinia())
  api.withdraw.mockReset()
})
afterEach(() => { document.body.innerHTML = '' })

describe('μορφή κλειδιού (ίδια με τον server)', () => {
  it('Crockford, 12 χαρακτήρες, I/L → 1, O → 0, παύλες και κενά αγνοούνται', () => {
    expect(normalizeAccessKey('abcd-efgh-jkmn')).toBe('ABCDEFGHJKMN')
    expect(normalizeAccessKey(' OIL0 1111 2222 ')).toBe('011011112222')
    expect(isValidAccessKey('ABCD-EFGH-JKM')).toBe(false)           // 11
    expect(isValidAccessKey('ABCD-EFGH-JKMU')).toBe(false)          // U δεν είναι Crockford
    expect(isValidAccessKey('')).toBe(false)
    expect(isValidAccessKey('A'.repeat(65))).toBe(false)
  })
})

describe('βήμα 1: «Είστε σίγουρος/η;»', () => {
  it('κείμενο, «Όχι» με την εστίαση, «Όχι» κλείνει χωρίς αίτημα', async () => {
    const w = await open()
    expect(dialog().textContent).toContain(WITHDRAW_CONFIRM_TITLE)
    expect(dialog().textContent).toContain(WITHDRAW_CONFIRM_COPY)
    expect(input()).toBeNull()
    await frame()
    expect(document.activeElement).toBe(button('Όχι'))
    button('Όχι').click()
    await flushPromises()
    expect(w.emitted('close')).toHaveLength(1)
    expect(api.withdraw).not.toHaveBeenCalled()
    w.unmount()
  })

  it('«Ναι» → βήμα 2 στο ίδιο πλαίσιο, εστίαση στο κλειδί', async () => {
    const w = await toStep2()
    expect(input()).not.toBeNull()
    expect(document.activeElement).toBe(input())
    expect(dialog().textContent).not.toContain(WITHDRAW_CONFIRM_COPY)
    w.unmount()
  })

  it('κλείσιμο και ξανά άνοιγμα: ξεκινά πάλι από το βήμα 1', async () => {
    const w = await toStep2()
    await w.setProps({ open: false })
    await w.setProps({ open: true })
    await flushPromises()
    expect(input()).toBeNull()
    w.unmount()
  })
})

describe('βήμα 2: κλειδί', () => {
  it('το κουμπί ενεργό μόνο με έγκυρη μορφή', async () => {
    const w = await toStep2()
    const submit = () => button('Διαγραφή λογαριασμού')
    expect(submit().disabled).toBe(true)
    await typeKey('ABCD-EFGH')
    expect(submit().disabled).toBe(true)
    await typeKey(KEY)
    expect(submit().disabled).toBe(false)
    w.unmount()
  })

  it('403 key_mismatch: μήνυμα στο πεδίο, τίποτα δεν σβήνεται', async () => {
    api.withdraw.mockRejectedValue(new ApiError(403, 'key_mismatch'))
    const w = await toStep2()
    await typeKey(KEY)
    button('Διαγραφή λογαριασμού').click()
    await flushPromises()
    expect(api.withdraw).toHaveBeenCalledWith('abcd-efgh-jkmn')
    expect(dialog().textContent).toContain(WITHDRAW_KEY_MISMATCH_COPY)
    expect(localStorage.getItem('pyramid.token')).toBe(TOKEN)
    expect(useAuthStore().token).toBe(TOKEN)
    expect(w.emitted('withdrawn')).toBeUndefined()
    w.unmount()
  })

  it('429: κλείδωμα με «σε N λεπτά», πεδίο ανενεργό', async () => {
    api.withdraw.mockRejectedValue(new ApiError(429, 'too_many_attempts', null, 600))
    const w = await toStep2()
    await typeKey(KEY)
    button('Διαγραφή λογαριασμού').click()
    await flushPromises()
    expect(dialog().textContent).toContain('σε 10 λεπτά')
    expect(input().disabled).toBe(true)
    expect(button('Διαγραφή λογαριασμού').disabled).toBe(true)
    expect(localStorage.getItem('pyramid.token')).toBe(TOKEN)
    w.unmount()
  })

  it('εκτός σύνδεσης: κείμενο και ανενεργό κουμπί· αποτυχία δικτύου: ίδιο κείμενο', async () => {
    const w = await toStep2()
    await typeKey(KEY)
    useUiStore().online = false
    await flushPromises()
    expect(dialog().textContent).toContain(WITHDRAW_OFFLINE_COPY)
    expect(button('Διαγραφή λογαριασμού').disabled).toBe(true)
    useUiStore().online = true
    await flushPromises()
    expect(dialog().textContent).not.toContain(WITHDRAW_OFFLINE_COPY)
    api.withdraw.mockRejectedValue(new ApiError(0, 'offline'))
    button('Διαγραφή λογαριασμού').click()
    await flushPromises()
    expect(dialog().textContent).toContain(WITHDRAW_OFFLINE_COPY)
    expect(localStorage.getItem('pyramid.queue.v1')).not.toBeNull()
    w.unmount()
  })

  it('επιτυχία: σβήνει κάθε pyramid.* (token, ουρά, cache, προτιμήσεις), έξοδος, εκπέμπει withdrawn', async () => {
    expect(useQueueStore().entries).toHaveLength(1)
    api.withdraw.mockResolvedValue(undefined)
    const w = await toStep2()
    await typeKey(KEY)
    button('Διαγραφή λογαριασμού').click()
    await flushPromises()
    expect(w.emitted('withdrawn')).toHaveLength(1)
    const left = Array.from({ length: localStorage.length }, (_, i) => localStorage.key(i))
    expect(left).toEqual(['other.app'])
    const auth = useAuthStore()
    expect(auth.token).toBeNull()
    expect(auth.isLoggedIn).toBe(false)
    expect(auth.onboarded).toBe(false)
    expect(auth.sessionExpired).toBe(false)
    expect(useQueueStore().entries).toEqual([])
    w.unmount()
  })
})
