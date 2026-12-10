// Διαγραφή (Απόφαση 2026-12-10): κουμπί μόνο για σημερινό γεύμα· τρόφιμο ή όλο το γεύμα· 409 meal_locked → ανανέωση·
// καταγραφή της ουράς που δεν στάλθηκε φεύγει μόνο από τη συσκευή· καμία ουρά διαγραφών (offline → σφάλμα).
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { installBrowser } from './helpers/browser'
import { ApiError } from '@/api/client'

const api = vi.hoisted(() => ({
  deleteMeal: vi.fn(), deleteMealItem: vi.fn(), listMeals: vi.fn(), listDays: vi.fn(), completeDay: vi.fn(), confirmMeal: vi.fn(),
}))
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()), ...api }))
vi.mock('@/api/feedback', () => ({ getFeedbackToday: vi.fn().mockResolvedValue({ messages: [], food_groups_today: [] }) }))
vi.mock('@/api/cards', () => ({ listCards: vi.fn().mockResolvedValue([]) }))
vi.mock('@/api/foods', () => ({ getFoodGroups: vi.fn().mockResolvedValue([]) }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import { canDeleteMeal, foodsLeftAfterDelete, type Meal } from '@/api/meals'
import { useMealsStore } from '@/stores/meals'
import { useQueueStore } from '@/stores/queue'
import { todayIso, addDays } from '@/lib/dates'

const item = (id: string) => ({ item_id: id, food_id: id, name_el: id, portion: 'medium' as const, food_group: 'fruit', ai_suggested: false })
const meal = (day: string, items = [item('a'), item('b')]): Meal =>
  ({ meal_id: 'm1', eaten_on: day, meal_slot: 'lunch', source: 'manual', created_at: '', items })

describe('ποιο γεύμα δείχνει διαγραφή', () => {
  it('μόνο το σημερινό· χθεσινό (και backdated) μόνο ανάγνωση', () => {
    const today = todayIso()
    expect(canDeleteMeal(meal(today), today)).toBe(true)
    expect(canDeleteMeal(meal(addDays(today, -1)), today)).toBe(false)
  })
})

describe('διαγραφή στο meals store', () => {
  beforeEach(() => {
    installBrowser(); setActivePinia(createPinia())
    for (const f of Object.values(api)) f.mockReset()
    api.listMeals.mockResolvedValue([]); api.listDays.mockResolvedValue([])
  })

  it('ένα τρόφιμο: φεύγει μόνο αυτό, το γεύμα μένει', async () => {
    const s = useMealsStore()
    const m = meal(todayIso()); s.upsertMeal(m)
    api.deleteMealItem.mockResolvedValue({ meal_deleted: false })
    api.listMeals.mockResolvedValue([{ ...m, items: [item('b')] }])             // ό,τι ξαναδίνει ο server
    expect(await s.deleteFromMeal(m, 'a')).toBe('deleted')
    expect(api.deleteMealItem).toHaveBeenCalledWith('m1', 'a')
    expect(s.meals.find((x) => x.meal_id === 'm1')?.items.map((i) => i.item_id)).toEqual(['b'])
  })

  it('το τελευταίο τρόφιμο διαγράφει το γεύμα', async () => {
    const s = useMealsStore()
    const m = meal(todayIso(), [item('a')]); s.upsertMeal(m)
    api.deleteMealItem.mockResolvedValue({ meal_deleted: true })
    await s.deleteFromMeal(m, 'a')
    expect(s.meals.some((x) => x.meal_id === 'm1')).toBe(false)
  })

  it('πλήρης ημέρα που ο server τη γύρισε σε μη πλήρη: το store το παίρνει από το /days', async () => {
    const s = useMealsStore()
    const m = meal(todayIso(), [item('a')]); s.upsertMeal(m)
    s.days = [{ day: todayIso(), completed: true }]
    expect(s.todayCompleted).toBe(true)
    api.deleteMealItem.mockResolvedValue({ meal_deleted: true })
    api.listDays.mockResolvedValue([{ day: todayIso(), completed: false }])
    await s.deleteFromMeal(m, 'a')
    expect(s.todayCompleted).toBe(false)
  })

  it('foodsLeftAfterDelete: τρόφιμο ή όλο το γεύμα', () => {
    const a = meal(todayIso()), b = { ...meal(todayIso(), [item('c')]), meal_id: 'm2' }
    expect(foodsLeftAfterDelete([a, b], a, 'a')).toBe(2)
    expect(foodsLeftAfterDelete([a, b], a)).toBe(1)
  })

  it('409 meal_locked: τίποτα δεν φεύγει τοπικά, ξαναφορτώνεται η ημέρα', async () => {
    const s = useMealsStore()
    const m = meal(todayIso()); s.upsertMeal(m)
    api.deleteMeal.mockRejectedValue(new ApiError(409, 'meal_locked'))
    api.listMeals.mockResolvedValue([m])
    expect(await s.deleteFromMeal(m)).toBe('locked')
    expect(api.listMeals).toHaveBeenCalledWith(m.eaten_on, m.eaten_on)
    expect(s.meals.some((x) => x.meal_id === 'm1')).toBe(true)
  })

  it('404: το γεύμα δεν υπάρχει πια, φεύγει τοπικά', async () => {
    const s = useMealsStore()
    const m = meal(todayIso()); s.upsertMeal(m)
    api.deleteMeal.mockRejectedValue(new ApiError(404, 'not_found'))
    expect(await s.deleteFromMeal(m)).toBe('gone')
    expect(s.meals.some((x) => x.meal_id === 'm1')).toBe(false)
  })

  it('εκτός σύνδεσης: σφάλμα, χωρίς ουρά διαγραφών και χωρίς τοπική αλλαγή', async () => {
    const s = useMealsStore()
    const m = meal(todayIso()); s.upsertMeal(m)
    api.deleteMeal.mockRejectedValue(new ApiError(0, 'offline'))
    api.listMeals.mockRejectedValue(new ApiError(0, 'offline'))
    await expect(s.deleteFromMeal(m)).rejects.toMatchObject({ status: 0 })
    expect(s.meals.some((x) => x.meal_id === 'm1')).toBe(true)
    expect(localStorage.getItem('pyramid.queue.v1')).toBeNull()
  })
})

describe('ουρά offline', () => {
  beforeEach(() => { installBrowser(); setActivePinia(createPinia()); for (const f of Object.values(api)) f.mockReset() })

  it('καταγραφή που δεν στάλθηκε ποτέ αφαιρείται μόνο τοπικά, χωρίς αίτημα', () => {
    const q = useQueueStore()
    const body = (id: string) => ({ client_meal_id: id, eaten_on: todayIso(), meal_slot: 'lunch' as const, source: 'manual' as const, items: [] })
    q.enqueue({ body: body('q1'), names: ['Μήλο'], groups: [] })
    q.enqueue({ body: body('q2'), names: ['Γάλα'], groups: [] })
    q.remove('q1')
    expect(q.pending.map((p) => p.id)).toEqual(['q2'])
    expect(JSON.parse(localStorage.getItem('pyramid.queue.v1')!).map((e: { body: { client_meal_id: string } }) => e.body.client_meal_id)).toEqual(['q2'])
    expect(api.confirmMeal).not.toHaveBeenCalled()
    expect(api.deleteMeal).not.toHaveBeenCalled()
  })
})
