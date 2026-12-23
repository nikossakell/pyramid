// @vitest-environment jsdom
// Αλλαγές 2026-12-17: «ημέρα» με τη ζώνη και το ρολόι της εφαρμογής, πλήρης μέρα χωρίς κουμπί, bubble μη αναγνωσμένων
// του Βοηθού, Ιστορικό χωρίς περιττά αιτήματα, γραμμές βοήθειας, μενού προφίλ που μένει ανοιχτό, αγαπημένο φαγητό.
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'

const api = vi.hoisted(() => ({ ask: vi.fn(), listMeals: vi.fn(), listDays: vi.fn(), getFoodGroups: vi.fn(), sound: vi.fn(),
  searchFoods: vi.fn(), getFoodAbout: vi.fn() }))
vi.mock('@/api/ask', () => ({ askQuestion: api.ask, QUESTION_MAX_LENGTH: 300, ASK_TIMEOUT_MS: 300_000 }))
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()), listMeals: api.listMeals, listDays: api.listDays }))
vi.mock('@/api/foods', () => ({ getFoodGroups: api.getFoodGroups, searchFoods: api.searchFoods, getFoodAbout: api.getFoodAbout }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))
vi.mock('@/lib/notifySound', () => ({ playNotifySound: api.sound }))

import { addDays, appHour, greeting, setAppClock, toIsoDate, todayIso, weekStart } from '@/lib/dates'
import { HELPLINES } from '@/lib/helplines'
import { useChatStore } from '@/stores/chat'
import { useMealsStore } from '@/stores/meals'
import { useMeStore } from '@/stores/me'
import { useUiStore } from '@/stores/ui'
import DayCompletePrompt from '@/components/today/DayCompletePrompt.vue'
import FavouritePicker from '@/components/profile/FavouritePicker.vue'
import { flushPromises } from '@vue/test-utils'

beforeEach(() => {
  installDom(); setActivePinia(createPinia())
  for (const f of Object.values(api)) f.mockReset()
  api.listMeals.mockResolvedValue([]); api.listDays.mockResolvedValue([]); api.getFoodGroups.mockResolvedValue([{ code: 'fruit', label_el: 'Φρούτα', shown: true, sort: 1 }])
})
afterEach(() => { setAppClock({ timezone: 'Europe/Athens', now: new Date().toISOString() }) })

describe('ημέρα της εφαρμογής (ίδια με backend και βάση)', () => {
  it('μεσάνυχτα Ελλάδας: 22:30 UTC είναι ήδη η επόμενη μέρα, ανεξάρτητα από τη ζώνη της συσκευής', () => {
    setAppClock({ timezone: 'Europe/Athens', now: '2026-12-17T22:30:00Z' })
    expect(todayIso()).toBe('2026-12-18')
    expect(appHour()).toBe(0)
    expect(greeting()).toBe('Καλημέρα!')
  })

  it('η ώρα του server μετρά, όχι η (λάθος) ώρα της συσκευής', () => {
    const device = Date.parse('2026-12-17T10:00:00Z')
    setAppClock({ timezone: 'Europe/Athens', now: '2026-12-19T10:00:00Z' }, device, device)    // συσκευή 2 μέρες πίσω
    expect(todayIso()).toBe(toIsoDate(new Date(Date.now() + 2 * 86_400_000)))
  })

  it('άγνωστη ζώνη αγνοείται· αριθμητική ημερομηνιών χωρίς θερινή ώρα', () => {
    setAppClock({ timezone: 'Europe/Athens', now: '2026-12-17T10:00:00Z' })
    setAppClock({ timezone: 'Not/AZone', now: '2026-12-17T10:00:00Z' })
    expect(todayIso()).toBe('2026-12-17')
    expect(addDays('2026-03-28', 2)).toBe('2026-03-30')
    expect(addDays('2026-10-24', 2)).toBe('2026-10-26')
    expect(weekStart('2026-12-17')).toBe('2026-12-14')
    expect(weekStart('2026-12-14')).toBe('2026-12-14')
  })
})

describe('πλήρης μέρα χωρίς κουμπί', () => {
  const text = (meals: number, completed = false) => mount(DayCompletePrompt, { props: { meals, completed } })
  it('λέει πόσα γεύματα λείπουν και δεν έχει κουμπί δήλωσης', () => {
    expect(text(0).text()).toBe('Πρόσθεσε ακόμα 2 γεύματα για να θεωρηθεί η μέρα πλήρης.')
    expect(text(1).text()).toBe('Πρόσθεσε ακόμα 1 γεύμα για να θεωρηθεί η μέρα πλήρης.')
    expect(text(2).text()).toContain('θα μετρήσει ως πλήρης μόλις τελειώσει')
    expect(text(1).find('button').exists()).toBe(false)
  })
})

describe('Βοηθός: μη αναγνωσμένα', () => {
  it('απάντηση όσο το παιδί είναι σε άλλη σελίδα → bubble και ήχος· το άνοιγμα τα μηδενίζει', async () => {
    api.ask.mockResolvedValue({ kind: 'answer', text: 'Οι φακές…' })
    const c = useChatStore()
    expect(c.unread).toBe(0)                                   // ο χαιρετισμός δεν μετρά (φτιάχτηκε πριν)
    c.setViewing(true)
    const p = c.ask('Τι έχουν οι φακές;')
    c.setViewing(false)                                        // έφυγε πριν έρθει η απάντηση
    await p
    expect(c.unread).toBe(1)
    expect(api.sound).toHaveBeenCalledTimes(1)
    c.setViewing(true)
    expect(c.unread).toBe(0)
    await c.ask('Και τα ρεβίθια;')
    expect(c.unread).toBe(0)
  })
})

describe('Ιστορικό: χωρίς περιττά αιτήματα', () => {
  it('ίδιο εύρος ξανά (αλλαγή Ημέρα / Εβδομάδα) δεν ξαναρωτά τον server· force ναι', async () => {
    const s = useMealsStore()
    const from = addDays(s.today, -6)
    await s.loadRange(from, s.today)
    await s.loadRange(s.today, s.today)                        // «Ημέρα» μέσα στην εβδομάδα που φορτώθηκε
    await s.loadRange(from, addDays(s.today, 3))               // μελλοντικές ημέρες δεν ζητούνται
    expect(api.listMeals).toHaveBeenCalledTimes(1)
    await s.loadRange(from, s.today, true)
    expect(api.listMeals).toHaveBeenCalledTimes(2)
    await s.loadRange(addDays(from, -7), addDays(from, -1))    // άλλη εβδομάδα
    expect(api.listMeals).toHaveBeenCalledTimes(3)
  })
})

describe('γραμμές βοήθειας', () => {
  it('ίδιες με το μήνυμα υποστήριξης· χωρίς 112, με το 166 (ΕΚΑΒ) τελευταίο', () => {
    expect(HELPLINES.map((h) => h.number)).toEqual(['1056', '116111', '11525', '166'])
  })
})

describe('μενού προφίλ', () => {
  it('μένει ανοιχτό σε πλοήγηση από το ίδιο το μενού, κλείνει σε άλλη πλοήγηση', () => {
    const ui = useUiStore()
    ui.profileMenuOpen = true
    ui.keepProfileMenuOnNextRoute()
    ui.routeChanged()
    expect(ui.profileMenuOpen).toBe(true)
    ui.routeChanged()
    expect(ui.profileMenuOpen).toBe(false)
  })
})

describe('αγαπημένο φαγητό', () => {
  it('από το προφίλ στον server· η παλιά τιμή της συσκευής σβήνεται', () => {
    localStorage.setItem('pyramid.favourite_food', 'παστίτσιο')
    const me = useMeStore()
    me.me = { arm: 'A', avatar_id: null, photo_available: false, photo_status: 'unavailable',
      favourite_food: { food_id: 'pastitsio', name_el: 'Παστίτσιο', food_group: 'refined_grains', about_el: '…' } }
    expect(me.favouriteFood).toBe('Παστίτσιο')
    expect(me.isFavourite(['x', 'pastitsio'])).toBe(true)
    expect(me.isFavourite(['x', null])).toBe(false)
    me.clear()
    expect(me.favouriteFood).toBe('')
    expect(localStorage.getItem('pyramid.favourite_food')).toBeNull()
  })
})

describe('πεδίο αγαπημένου φαγητού', () => {
  it('ένα πλαίσιο (όχι .input μέσα σε πλαίσιο)· ↓ και Enter διαλέγουν, και φαίνεται η περιγραφή', async () => {
    vi.useFakeTimers()
    api.searchFoods.mockResolvedValue([{ food_id: 'pastitsio', name_el: 'Παστίτσιο', food_group: 'refined_grains' },
      { food_id: 'pasta', name_el: 'Μακαρόνια', food_group: 'refined_grains' }])
    api.getFoodAbout.mockResolvedValue({ food_id: 'pasta', name_el: 'Μακαρόνια', food_group: 'refined_grains', about_el: 'Σου δίνει ενέργεια.' })
    const w = mount(FavouritePicker, { props: { modelValue: null, 'onUpdate:modelValue': (v: unknown) => w.setProps({ modelValue: v as null }) } })
    expect(w.findAll('input')).toHaveLength(1)
    expect(w.find('input').classes()).not.toContain('input')
    await w.find('input').setValue('πα')
    await vi.advanceTimersByTimeAsync(250)
    await flushPromises()
    expect(w.findAll('[role="option"]')).toHaveLength(2)
    await w.find('input').trigger('keydown', { key: 'ArrowDown' })
    await w.find('input').trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(api.getFoodAbout).toHaveBeenCalledWith('pasta')
    expect(w.text()).toContain('Σου δίνει ενέργεια.')
    vi.useRealTimers()
  })
})
