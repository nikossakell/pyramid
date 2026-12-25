// Δεδομένα στη συσκευή (item 5): η λήξη σύνδεσης (M09) σβήνει την cache όπως η Έξοδος· η ουρά μένει για τον ΙΔΙΟ
// συμμετέχοντα και στέλνεται μετά την επόμενη είσοδο, ενώ άλλος συμμετέχων τη βρίσκει άδεια (με toast). Χθεσινή
// ανατροφοδότηση από την cache δεν εμφανίζεται ποτέ (ούτε εκτός σύνδεσης).
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { installBrowser } from './helpers/browser'
import { ApiError } from '@/api/client'

const api = vi.hoisted(() => ({
  login: vi.fn(), listMeals: vi.fn(), listDays: vi.fn(), confirmMeal: vi.fn(),
  getFeedbackToday: vi.fn(), listCards: vi.fn(), getFoodGroups: vi.fn(),
}))
vi.mock('@/api/auth', () => ({ login: api.login }))
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()),
  listMeals: api.listMeals, listDays: api.listDays, confirmMeal: api.confirmMeal }))
vi.mock('@/api/feedback', () => ({ getFeedbackToday: api.getFeedbackToday }))
vi.mock('@/api/cards', () => ({ listCards: api.listCards }))
vi.mock('@/api/foods', () => ({ getFoodGroups: api.getFoodGroups }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import { useAuthStore } from '@/stores/auth'
import { useMealsStore } from '@/stores/meals'
import { QUEUE_OTHER_OWNER_COPY, useQueueStore } from '@/stores/queue'
import { useUiStore } from '@/stores/ui'
import { subjectOf } from '@/lib/jwt'
import { addDays, todayIso } from '@/lib/dates'
import type { ConfirmBody } from '@/api/meals'

const b64 = (o: object) => btoa(JSON.stringify(o)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
const jwt = (sub: string) => `h.${b64({ sub, tv: 0, exp: 9999999999 })}.s`
const body = (id: string): ConfirmBody => ({ client_meal_id: id, eaten_on: todayIso(), meal_slot: 'lunch', source: 'manual',
  items: [{ food_id: 'apple', portion: 'small', ai_suggested: false }] })
const fresh = () => setActivePinia(createPinia())

beforeEach(() => {
  installBrowser(); fresh()
  for (const f of Object.values(api)) f.mockReset()
  api.listMeals.mockResolvedValue([]); api.listDays.mockResolvedValue([]); api.listCards.mockResolvedValue([])
  api.getFoodGroups.mockResolvedValue([])
  api.getFeedbackToday.mockResolvedValue({ messages: [{ id: 'f1', text: 'Μπράβο για τα φρούτα' }], food_groups_today: ['fruit'] })
})

async function loginAs(sub: string): Promise<void> {
  api.login.mockResolvedValue({ access_token: jwt(sub), token_type: 'bearer', expires_in: 3600 })
  await useAuthStore().login('KEY')
}

it('subjectOf διαβάζει το sub χωρίς επαλήθευση· άκυρο token → null', () => {
  expect(subjectOf(jwt('p-1'))).toBe('p-1')
  expect(subjectOf('garbage')).toBeNull()
  expect(subjectOf(null)).toBeNull()
})

describe('λήξη σύνδεσης και ουρά', () => {
  it('M09: σβήνει την cache όπως η Έξοδος, κρατά την ουρά', async () => {
    await loginAs('p-1')
    await useMealsStore().loadToday()
    useQueueStore().enqueue({ body: body('q1'), names: ['Μήλο'], groups: ['fruit'] })
    useAuthStore().expire()
    expect(localStorage.getItem('pyramid.cache.v1')).toBeNull()
    expect(useMealsStore().meals).toEqual([])
    expect(useQueueStore().entries).toHaveLength(1)
  })

  it('ίδιος συμμετέχων ξαναμπαίνει: η ουρά μένει και στέλνεται με το ίδιο client_meal_id', async () => {
    await loginAs('p-1')
    useQueueStore().enqueue({ body: body('q1'), names: ['Μήλο'], groups: ['fruit'] })
    useAuthStore().expire()
    fresh()                                                    // και μετά από επανεκκίνηση της εφαρμογής
    await loginAs('p-1')
    const q = useQueueStore()
    expect(q.entries).toHaveLength(1)
    api.confirmMeal.mockResolvedValue({})
    await q.flush()
    expect(api.confirmMeal).toHaveBeenCalledWith(expect.objectContaining({ client_meal_id: 'q1' }))
    expect(useUiStore().toasts.some((t) => t.text === QUEUE_OTHER_OWNER_COPY)).toBe(false)
  })

  it('άλλος συμμετέχων: η ουρά του προηγούμενου σβήνεται με toast και δεν στέλνεται', async () => {
    await loginAs('p-1')
    useQueueStore().enqueue({ body: body('q1'), names: ['Μήλο'], groups: ['fruit'] })
    useAuthStore().expire()
    fresh()
    await loginAs('p-2')
    const q = useQueueStore()
    expect(q.entries).toEqual([])
    expect(localStorage.getItem('pyramid.queue.v1')).toBeNull()
    expect(useUiStore().toasts.map((t) => t.text)).toContain(QUEUE_OTHER_OWNER_COPY)
    await q.flush()
    expect(api.confirmMeal).not.toHaveBeenCalled()
  })

  it('η Έξοδος σβήνει πάντα την ουρά', async () => {
    await loginAs('p-1')
    useQueueStore().enqueue({ body: body('q1'), names: [], groups: [] })
    useAuthStore().logout()
    expect(useQueueStore().entries).toEqual([])
  })
})

describe('ανατροφοδότηση από την cache', () => {
  it('σήμερα: εμφανίζεται και εκτός σύνδεσης', async () => {
    await useMealsStore().loadToday()
    fresh()
    api.listMeals.mockRejectedValue(new ApiError(0, 'offline'))
    const s = useMealsStore()
    await s.loadToday()
    expect(s.feedback?.messages.map((m) => m.id)).toEqual(['f1'])
  })

  it('χθεσινή: δεν εμφανίζεται ποτέ εκτός σύνδεσης', async () => {
    const yesterday = addDays(todayIso(), -1)
    localStorage.setItem('pyramid.cache.v1', JSON.stringify({ savedOn: yesterday, meals: [], days: [], cards: [],
      groups: [{ code: 'fruit', label_el: 'Φρούτα', shown: true, sort: 1 }],
      feedback: { messages: [{ id: 'old', text: 'χθες' }], food_groups_today: ['fruit'] }, feedbackOn: yesterday }))
    fresh()
    api.listMeals.mockRejectedValue(new ApiError(0, 'offline'))
    const s = useMealsStore()
    expect(s.feedback).toBeNull()
    await s.loadToday()
    expect(s.feedback).toBeNull()
    expect(s.groupsToday).toEqual([])
  })

  it('παλιά cache χωρίς ημέρα ανατροφοδότησης: κρύβεται', () => {
    localStorage.setItem('pyramid.cache.v1', JSON.stringify({ savedOn: todayIso(), meals: [], days: [], groups: [], cards: [],
      feedback: { messages: [{ id: 'x', text: 'x' }], food_groups_today: [] } }))
    fresh()
    expect(useMealsStore().feedback).toBeNull()
  })
})

describe('«Σήμερα» και κάρτες', () => {
  it('σφάλμα στις κάρτες (500): τα γεύματα της ημέρας φορτώνουν, οι κάρτες μένουν όπως ήταν', async () => {
    const m = useMealsStore()
    const old = [{ id: 'a', day: '2026-12-24', opened: true, cards: [] }]
    m.cards = old
    api.listMeals.mockResolvedValue([{ meal_id: 'm1', eaten_on: todayIso(), items: [] }])
    api.listCards.mockRejectedValue(new ApiError(500, 'error'))
    await expect(m.loadToday()).resolves.toBe(true)
    expect(m.mealsToday).toHaveLength(1)
    expect(m.cards).toEqual(old)
  })
  it('401 στις κάρτες: περνά κανονικά, για να λήξει η σύνδεση', async () => {
    api.listCards.mockRejectedValue(new ApiError(401, 'unauthorized'))
    await expect(useMealsStore().loadToday()).rejects.toMatchObject({ status: 401 })
  })
})
