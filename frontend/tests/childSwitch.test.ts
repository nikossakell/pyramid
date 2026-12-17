// Δύο παιδιά στην ίδια συσκευή (π.χ. αδέρφια, 2026-12-14): η συνομιλία του Βοηθού, το προφίλ, το «αγαπημένο φαγητό»
// και η πρόχειρη καταγραφή του ενός ΔΕΝ φαίνονται στο άλλο. Και: το μήνυμα προς την ομάδα μέσα στο μήνυμα υποστήριξης.
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { installBrowser } from './helpers/browser'
import { ApiError } from '@/api/client'

const api = vi.hoisted(() => ({ login: vi.fn(), ask: vi.fn(), help: vi.fn(), updateMe: vi.fn() }))
vi.mock('@/api/auth', () => ({ login: api.login }))
vi.mock('@/api/ask', () => ({ askQuestion: api.ask, QUESTION_MAX_LENGTH: 300, ASK_TIMEOUT_MS: 300_000 }))
vi.mock('@/api/me', () => ({ sendHelpMessage: api.help, getMe: vi.fn(), updateMe: api.updateMe, withdraw: vi.fn() }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import { useAuthStore } from '@/stores/auth'
import { useChatStore } from '@/stores/chat'
import { useMeStore } from '@/stores/me'
import { useLogStore } from '@/stores/log'

const b64 = (o: object) => btoa(JSON.stringify(o)).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_')
const jwt = (sub: string) => `${b64({ alg: 'HS256' })}.${b64({ sub })}.sig`
const session = (sub: string) => ({ access_token: jwt(sub), token_type: 'bearer', expires_in: 3600 })

beforeEach(() => {
  installBrowser(); setActivePinia(createPinia())
  for (const f of Object.values(api)) f.mockReset()
  api.ask.mockResolvedValue({ kind: 'answer', text: 'Ο σίδηρος…' })
})

async function childChats(sub: string): Promise<void> {
  api.login.mockResolvedValueOnce(session(sub))
  await useAuthStore().login('KEY')
  await useChatStore().ask(`ερώτηση του ${sub}`)
  // το αγαπημένο φαγητό είναι πια στο προφίλ στον server (2026-12-17): στη μνήμη μόνο ως μέρος του /me
  api.updateMe.mockResolvedValueOnce({ arm: 'A', avatar_id: null, photo_available: false, photo_status: 'unavailable',
    favourite_food: { food_id: `f-${sub}`, name_el: `φαγητό του ${sub}`, food_group: 'legumes', about_el: '…' } })
  await useMeStore().setFavourite(`f-${sub}`)
  expect(useMeStore().favouriteFood).toBe(`φαγητό του ${sub}`)
  useLogStore().text = `πρόχειρο του ${sub}`
}

const texts = () => useChatStore().messages.map((m) => m.text).join(' | ')

describe('άλλο παιδί στην ίδια συσκευή', () => {
  it('μετά την Έξοδο: καμία ερώτηση, κανένα προφίλ του προηγούμενου', async () => {
    await childChats('child-a')
    expect(texts()).toContain('ερώτηση του child-a')
    useAuthStore().logout()
    expect(texts()).not.toContain('child-a')
    expect(useChatStore().messages).toHaveLength(1)                  // μόνο ο χαιρετισμός
    expect(useMeStore().favouriteFood).toBe('')
    expect(localStorage.getItem('pyramid.favourite_food')).toBeNull()
    expect(useLogStore().text).toBe('')
  })

  it('λήξη σύνδεσης (M09) και είσοδος ΑΛΛΟΥ παιδιού χωρίς Έξοδο: η μνήμη του πρώτου σβήνει', async () => {
    await childChats('child-a')
    useAuthStore().expire()
    api.login.mockResolvedValueOnce(session('child-b'))
    await useAuthStore().login('KEY-B')
    expect(texts()).not.toContain('child-a')
    expect(useMeStore().favouriteFood).toBe('')
    expect(useLogStore().text).toBe('')
  })

  it('λήξη σύνδεσης και είσοδος του ΙΔΙΟΥ παιδιού: η συζήτηση μένει', async () => {
    await childChats('child-a')
    useAuthStore().expire()
    api.login.mockResolvedValueOnce(session('child-a'))
    await useAuthStore().login('KEY')
    expect(texts()).toContain('ερώτηση του child-a')
  })
})

describe('μήνυμα προς την ομάδα (μήνυμα υποστήριξης)', () => {
  const support = { kind: 'support', text: 'Σε ευχαριστώ…', helplines: [{ number: '1056', label: 'x' }] }

  it('χωρίς help_token δεν υπάρχει πλαίσιο', async () => {
    api.ask.mockResolvedValue(support)
    const c = useChatStore()
    await c.ask('δεν θέλω να τρώω')
    const m = c.messages.at(-1)!
    expect(m.role === 'ai' && m.help).toBeFalsy()
  })

  it('στέλνει μία φορά με το token και μετά το ξεχνά', async () => {
    api.ask.mockResolvedValue({ ...support, help_token: 'tok' })
    api.help.mockResolvedValue({ sent: true })
    const c = useChatStore()
    await c.ask('δεν θέλω να τρώω')
    const m = c.messages.at(-1)!
    expect(m).toMatchObject({ help: 'open', helpToken: 'tok' })
    await c.sendHelp(m.id, '  ντρέπομαι  ')
    expect(api.help).toHaveBeenCalledWith('tok', 'ντρέπομαι')
    expect(m).toMatchObject({ help: 'sent', helpToken: undefined })
    await c.sendHelp(m.id, 'ξανά')
    expect(api.help).toHaveBeenCalledTimes(1)
  })

  it('σφάλματα: 429 όριο, 410 έληξε, άλλο σφάλμα → ξανά δοκιμή με το ίδιο token', async () => {
    api.ask.mockResolvedValue({ ...support, help_token: 'tok' })
    const c = useChatStore()
    await c.ask('α'); await c.ask('β'); await c.ask('γ')
    const [m1, m2, m3] = c.messages.filter((m) => m.role === 'ai' && m.help)
    api.help.mockRejectedValueOnce(new ApiError(429, 'help_limit'))
    await c.sendHelp(m1.id, 'x')
    api.help.mockRejectedValueOnce(new ApiError(410, 'expired'))
    await c.sendHelp(m2.id, 'x')
    api.help.mockRejectedValueOnce(new ApiError(0, 'offline'))
    await c.sendHelp(m3.id, 'x')
    expect([m1, m2, m3].map((m) => m.role === 'ai' && m.help)).toEqual(['limit', 'expired', 'failed'])
    expect(m3).toMatchObject({ helpToken: 'tok' })
  })
})
