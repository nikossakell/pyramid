// @vitest-environment jsdom
// Δοκιμές mount (@vue/test-utils + jsdom): PortionChoice (S08) και MealDetail (S12β, διαγραφή μόνο σήμερα, M07).
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'

const api = vi.hoisted(() => ({ deleteMeal: vi.fn(), deleteMealItem: vi.fn(), listMeals: vi.fn(), listDays: vi.fn() }))
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()), ...api }))
vi.mock('@/api/feedback', () => ({ getFeedbackToday: vi.fn().mockResolvedValue({ messages: [], food_groups_today: [] }) }))
vi.mock('@/api/cards', () => ({ listCards: vi.fn().mockResolvedValue([]) }))
vi.mock('@/api/foods', () => ({ getFoodGroups: vi.fn().mockResolvedValue([]) }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import PortionChoice from '@/components/log/PortionChoice.vue'
import MealDetail from '@/components/history/MealDetail.vue'
import type { Meal, MealItem } from '@/api/meals'
import { DAY_REOPENS_COPY, PAST_MEAL_COPY } from '@/lib/copy'
import { addDays, todayIso } from '@/lib/dates'
import { useMealsStore } from '@/stores/meals'

describe('PortionChoice', () => {
  it('τρία radio, επιλεγμένο το modelValue, κλικ → update:modelValue', async () => {
    const w = mount(PortionChoice, { props: { modelValue: 'medium' } })
    const radios = w.findAll('[role="radio"]')
    expect(radios.map((r) => r.text())).toEqual(['Μικρή', 'Μεσαία', 'Μεγάλη'])
    expect(radios.map((r) => r.attributes('aria-checked'))).toEqual(['false', 'true', 'false'])
    expect(radios.map((r) => r.attributes('tabindex'))).toEqual(['-1', '0', '-1'])     // roving tabindex
    await radios[2].trigger('click')
    expect(w.emitted('update:modelValue')).toEqual([['large']])
  })

  it('βελάκια μέσα στην ομάδα, με αναδίπλωση', async () => {
    const w = mount(PortionChoice, { props: { modelValue: 'large' } })
    const group = w.get('[role="radiogroup"]')
    await group.trigger('keydown', { key: 'ArrowRight' })
    await group.trigger('keydown', { key: 'ArrowLeft' })
    await group.trigger('keydown', { key: 'Enter' })
    expect(w.emitted('update:modelValue')).toEqual([['small'], ['medium']])
  })

  it('η ομάδα έχει ετικέτα', () => {
    const w = mount(PortionChoice, { props: { modelValue: 'small', label: 'Μερίδα: Φακές' } })
    const id = w.get('[role="radiogroup"]').attributes('aria-labelledby')!
    expect(w.get(`[id="${id}"]`).text()).toBe('Μερίδα: Φακές')
  })
})

const item = (id: string, name = id) => ({ item_id: id, food_id: id, name_el: name, portion: 'small' as const, food_group: 'fruit', ai_suggested: false })
const meal = (day: string, items = [item('a', 'Μήλο'), item('b', 'Γάλα')]): Meal =>
  ({ meal_id: 'm1', eaten_on: day, meal_slot: 'lunch', source: 'manual', created_at: '', items })

describe('MealDetail', () => {
  beforeEach(() => {
    installDom(); setActivePinia(createPinia())
    for (const f of Object.values(api)) f.mockReset()
    api.listMeals.mockResolvedValue([]); api.listDays.mockResolvedValue([])
  })
  afterEach(() => { document.body.innerHTML = '' })

  const mountDetail = (m: Meal) => mount(MealDetail, { props: { meal: m }, attachTo: document.body })

  it('σημερινό γεύμα: μόνο «Διαγραφή γεύματος», κανένα κουμπί στα τρόφιμα· μερίδα μόνο ως κείμενο', () => {
    const w = mountDetail(meal(todayIso()))
    expect(w.findAll('.cell button')).toHaveLength(0)
    expect(w.text()).toContain('Διαγραφή γεύματος')
    expect(w.findAll('.portion').map((p) => p.text())).toEqual(['Μικρή μερίδα', 'Μικρή μερίδα'])
    expect(w.find('[role="radiogroup"]').exists()).toBe(false)                                  // καμία επεξεργασία μερίδας
    w.unmount()
  })

  it('χθεσινό γεύμα: κανένα κουμπί διαγραφής, ουδέτερο κείμενο', () => {
    const w = mountDetail(meal(addDays(todayIso(), -1)))
    expect(w.findAll('.cell button')).toHaveLength(0)
    expect(w.text()).not.toContain('Διαγραφή γεύματος')
    expect(w.text()).toContain(PAST_MEAL_COPY)
    w.unmount()
  })

  it('τρόφιμο: M07 → Διαγραφή → DELETE /items, το γεύμα μένει', async () => {
    const m = meal(todayIso())
    useMealsStore().upsertMeal(m)
    api.deleteMealItem.mockResolvedValue({ meal_deleted: false })
    const w = mountDetail(m)
    ;(w.vm as unknown as { openDelete: (i: MealItem) => void }).openDelete(m.items[0]); await flushPromises()
    const dialog = document.querySelector('[role="alertdialog"]')!
    expect(dialog.textContent).toContain('Να φύγει το «Μήλο»;')
    const confirm = [...dialog.querySelectorAll('button')].find((b) => b.textContent?.includes('Διαγραφή'))!
    confirm.click()
    await flushPromises()
    expect(api.deleteMealItem).toHaveBeenCalledWith('m1', 'a')
    expect(w.emitted('deleted')).toBeUndefined()
    expect(document.querySelector('[role="alertdialog"]')).toBeNull()
    w.unmount()
  })

  const openItemDialog = async (m: Meal, completed: boolean, others: Meal[] = []) => {
    const s = useMealsStore()
    for (const x of [m, ...others]) s.upsertMeal(x)
    s.days = [{ day: todayIso(), completed }]
    const w = mountDetail(m)
    ;(w.vm as unknown as { openDelete: (i: MealItem) => void }).openDelete(m.items[0]); await flushPromises()
    return { w, text: document.querySelector('[role="alertdialog"]')!.textContent ?? '' }
  }

  it('πλήρης ημέρα που μένει με < 2 τρόφιμα: το M07 προειδοποιεί', async () => {
    const other = { ...meal(todayIso(), [item('c', 'Ψωμί')]), meal_id: 'm2', meal_slot: 'dinner' as const }
    const { w, text } = await openItemDialog(meal(todayIso(), [item('a', 'Μήλο')]), true, [other])    // 2 → 1
    expect(text).toContain(DAY_REOPENS_COPY)
    w.unmount()
  })

  it('χωρίς προειδοποίηση με ≥ 2 τρόφιμα ή όταν η ημέρα δεν είναι πλήρης', async () => {
    const other = { ...meal(todayIso(), [item('c', 'Ψωμί')]), meal_id: 'm2', meal_slot: 'dinner' as const }
    const a = await openItemDialog(meal(todayIso()), true, [other])                                // 3 → 2
    expect(a.text).not.toContain(DAY_REOPENS_COPY)
    a.w.unmount(); document.body.innerHTML = ''
    setActivePinia(createPinia())
    const b = await openItemDialog(meal(todayIso(), [item('a', 'Μήλο')]), false, [other])
    expect(b.text).not.toContain(DAY_REOPENS_COPY)
    b.w.unmount()
  })

  it('Άκυρο: τίποτα δεν στέλνεται', async () => {
    const w = mountDetail(meal(todayIso()))
    await w.findAll('button').find((b) => b.text().includes('Διαγραφή γεύματος'))!.trigger('click')
    const dialog = document.querySelector('[role="alertdialog"]')!
    expect(dialog.textContent).toContain('Να διαγραφεί το')
    ;[...dialog.querySelectorAll('button')].find((b) => b.textContent?.includes('Άκυρο'))!.click()
    await flushPromises()
    expect(api.deleteMeal).not.toHaveBeenCalled()
    w.unmount()
  })
})
