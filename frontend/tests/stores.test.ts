// Stores: auth (συνεδρία, logout, M09), meals (cache για offline, καθάρισμα στο logout), log (η εικόνα ξεχνιέται μετά
// την ανάλυση), queue (σειρά, ίδιο client_meal_id, 422/409 φεύγουν με toast, άλλο σφάλμα σταματά το flush).
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { installBrowser, type FakeBrowser } from './helpers/browser'
import { ApiError } from '@/api/client'

const api = vi.hoisted(() => ({
  login: vi.fn(), listMeals: vi.fn(), listDays: vi.fn(), confirmMeal: vi.fn(), analyzePhoto: vi.fn(),
  getFeedbackToday: vi.fn(), listCards: vi.fn(), getFoodGroups: vi.fn(),
}))
vi.mock('@/api/auth', () => ({ login: api.login }))
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()),
  listMeals: api.listMeals, listDays: api.listDays, confirmMeal: api.confirmMeal, analyzePhoto: api.analyzePhoto }))
vi.mock('@/api/feedback', () => ({ getFeedbackToday: api.getFeedbackToday }))
vi.mock('@/api/cards', () => ({ listCards: api.listCards }))
vi.mock('@/api/foods', () => ({ getFoodGroups: api.getFoodGroups }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import { useAuthStore } from '@/stores/auth'
import { useMealsStore } from '@/stores/meals'
import { useLogStore } from '@/stores/log'
import { QUEUE_REJECTED_COPY, useQueueStore } from '@/stores/queue'
import { useUiStore } from '@/stores/ui'
import { todayIso } from '@/lib/dates'
import type { ConfirmBody, Meal } from '@/api/meals'

let browser: FakeBrowser
const meal = (id: string): Meal => ({ meal_id: id, eaten_on: todayIso(), meal_slot: 'lunch', source: 'manual', created_at: '',
  items: [{ item_id: 'i', food_id: 'apple', name_el: 'Μήλο', portion: 'medium', food_group: 'fruit', ai_suggested: false }] })
const body = (id: string): ConfirmBody => ({ client_meal_id: id, eaten_on: todayIso(), meal_slot: 'lunch', source: 'manual',
  items: [{ food_id: 'apple', portion: 'medium', ai_suggested: false }] })

function fresh(): void { setActivePinia(createPinia()) }
beforeEach(() => {
  browser = installBrowser(); fresh()
  for (const f of Object.values(api)) f.mockReset()
  api.listMeals.mockResolvedValue([meal('m1')]); api.listDays.mockResolvedValue([])
  api.getFeedbackToday.mockResolvedValue({ messages: [{ id: 'f', text: 'Μπράβο' }], food_groups_today: ['fruit'] })
  api.listCards.mockResolvedValue([]); api.getFoodGroups.mockResolvedValue([])
})

describe('auth', () => {
  it('login: token και λήξη σε localStorage, ποτέ το κλειδί', async () => {
    api.login.mockResolvedValue({ access_token: 'jwt', token_type: 'bearer', expires_in: 3600 })
    const a = useAuthStore()
    await a.login('  ABCD-EFGH ')
    expect(api.login).toHaveBeenCalledWith('ABCD-EFGH')
    expect(a.isLoggedIn).toBe(true)
    expect(localStorage.getItem('pyramid.token')).toBe('jwt')
    expect(Number(localStorage.getItem('pyramid.token_expires_at'))).toBeGreaterThan(Date.now())
    expect([...Array(localStorage.length).keys()].map((i) => localStorage.getItem(localStorage.key(i)!)).join()).not.toContain('ABCD')
  })

  it('logout: σβήνει token, cache και ουρά', async () => {
    localStorage.setItem('pyramid.token', 'jwt'); localStorage.setItem('pyramid.token_expires_at', String(Date.now() + 60_000))
    fresh()
    await useMealsStore().loadToday()
    useQueueStore().enqueue({ body: body('q1'), names: [], groups: [] })
    useAuthStore().logout()
    expect(localStorage.getItem('pyramid.token')).toBeNull()
    expect(localStorage.getItem('pyramid.cache.v1')).toBeNull()
    expect(localStorage.getItem('pyramid.queue.v1')).toBeNull()
  })

  it('expire (401 με token) → M09 και αποσύνδεση· η cache σβήνει, η ουρά μένει (βλ. localData.test.ts)', async () => {
    localStorage.setItem('pyramid.token', 'jwt'); fresh()
    await useMealsStore().loadToday()
    useQueueStore().enqueue({ body: body('q1'), names: [], groups: [] })
    const a = useAuthStore()
    a.expire()
    expect(a.sessionExpired).toBe(true)
    expect(a.isLoggedIn).toBe(false)
    expect(localStorage.getItem('pyramid.cache.v1')).toBeNull()
    expect(localStorage.getItem('pyramid.queue.v1')).not.toBeNull()
  })
})

describe('meals', () => {
  it('η τελευταία φόρτωση μένει σε cache και διαβάζεται στο επόμενο άνοιγμα (offline)', async () => {
    await useMealsStore().loadToday()
    expect(JSON.parse(localStorage.getItem('pyramid.cache.v1')!).meals[0].meal_id).toBe('m1')
    fresh()
    const s = useMealsStore()
    expect(s.fromCache).toBe(true)
    expect(s.mealsToday.map((m) => m.meal_id)).toEqual(['m1'])
  })

  it('offline: loadToday επιστρέφει false και κρατά τα αποθηκευμένα', async () => {
    await useMealsStore().loadToday()
    fresh()
    api.listMeals.mockRejectedValue(new ApiError(0, 'offline'))
    const s = useMealsStore()
    expect(await s.loadToday()).toBe(false)
    expect(s.meals).toHaveLength(1)
  })

  it('clear σβήνει δεδομένα και cache', async () => {
    const s = useMealsStore()
    await s.loadToday()
    s.clear()
    expect(s.meals).toEqual([])
    expect(localStorage.getItem('pyramid.cache.v1')).toBeNull()
  })
})

describe('log', () => {
  it('η εικόνα ξεχνιέται μετά την ανάλυση, και σε επιτυχία και σε σφάλμα', async () => {
    const log = useLogStore()
    api.analyzePhoto.mockResolvedValue({ analysis_id: 'a', suggestions: [], needs_confirmation: true })
    log.setImage(new Blob(['x']))
    await log.analyzeImage()
    expect(log.image).toBeNull()
    api.analyzePhoto.mockRejectedValue(new ApiError(422, 'rejected'))
    log.setImage(new Blob(['y']))
    await expect(log.analyzeImage()).rejects.toMatchObject({ status: 422 })
    expect(log.image).toBeNull()
  })

  it('χωρίς εικόνα δεν στέλνεται τίποτα· start μηδενίζει εικόνα και αρχείο', async () => {
    const log = useLogStore()
    expect(await log.analyzeImage()).toBeNull()
    expect(api.analyzePhoto).not.toHaveBeenCalled()
    log.setImage(new Blob(['x'])); log.setUpload(new File(['x'], 'a.jpg'))
    const before = log.clientMealId
    log.start()
    expect([log.image, log.upload]).toEqual([null, null])
    expect(log.clientMealId).not.toBe(before)
  })
})

describe('queue', () => {
  it('στέλνει με τη σειρά, με το ίδιο client_meal_id, και αδειάζει', async () => {
    const q = useQueueStore()
    q.enqueue({ body: body('q1'), names: [], groups: [] })
    q.enqueue({ body: body('q2'), names: [], groups: [] })
    api.confirmMeal.mockResolvedValue({})
    expect(await q.flush()).toEqual({ sent: 2, rejected: 0 })
    expect(api.confirmMeal.mock.calls.map((c) => c[0].client_meal_id)).toEqual(['q1', 'q2'])
    expect(q.entries).toEqual([])
  })

  it('422 / 409 φεύγουν με ήπιο toast· οι επόμενες στέλνονται', async () => {
    const q = useQueueStore()
    for (const id of ['q1', 'q2', 'q3']) q.enqueue({ body: body(id), names: [], groups: [] })
    api.confirmMeal.mockRejectedValueOnce(new ApiError(422, 'eaten_on_out_of_range'))
      .mockRejectedValueOnce(new ApiError(409, 'client_meal_id_conflict')).mockResolvedValueOnce({})
    expect(await q.flush()).toEqual({ sent: 1, rejected: 2 })
    expect(q.entries).toEqual([])
    expect(useUiStore().toasts.filter((t) => t.text === QUEUE_REJECTED_COPY)).toHaveLength(2)
  })

  it('άλλο σφάλμα (offline, 5xx) σταματά το flush και κρατά τις εγγραφές· η επόμενη φορά ξαναστέλνει το ίδιο κλειδί', async () => {
    const q = useQueueStore()
    q.enqueue({ body: body('q1'), names: [], groups: [] })
    q.enqueue({ body: body('q2'), names: [], groups: [] })
    api.confirmMeal.mockRejectedValueOnce(new ApiError(503, 'service_unavailable'))
    expect(await q.flush()).toEqual({ sent: 0, rejected: 0 })
    expect(q.entries.map((e) => e.body.client_meal_id)).toEqual(['q1', 'q2'])
    expect(api.confirmMeal).toHaveBeenCalledTimes(1)
    api.confirmMeal.mockResolvedValue({})
    await q.flush()
    expect(api.confirmMeal.mock.calls.map((c) => c[0].client_meal_id)).toEqual(['q1', 'q1', 'q2'])
  })

  it('εκτός σύνδεσης δεν επιχειρεί καν', async () => {
    const q = useQueueStore()
    q.enqueue({ body: body('q1'), names: [], groups: [] })
    browser.setOnline(false)
    expect(await q.flush()).toEqual({ sent: 0, rejected: 0 })
    expect(api.confirmMeal).not.toHaveBeenCalled()
  })
})
