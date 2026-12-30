// @vitest-environment jsdom
// Fridge Fight, οθόνες: οδηγίες «?» σε κάθε οθόνη και παύση της μάχης, ο Ταπ κρυμμένος όσο είναι ανοιχτή η Βοήθεια
// (κανόνας 9), καμία κλήση δικτύου μέσα στη μάχη (κανόνας 10), πακέτο M03 (open μία φορά, κάρτες μία φορά, άδειο, γεμάτη συλλογή,
// επανάληψη, διακοπή, τελεία), τοπική κατάσταση ανά συμμετέχοντα, η νίκη δεν δίνει κάρτες (κανόνας 6).
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'

const api = vi.hoisted(() => ({ listCards: vi.fn(), getGameState: vi.fn(), openCard: vi.fn() }))
vi.mock('@/api/cards', () => api)
const draw = vi.hoisted(() => vi.fn())
vi.mock('@/game/render/renderer', () => ({ Renderer: class { resize(): void {} draw = draw } }))
vi.mock('@/game/render/assets', () => ({ loadBattleAssets: () => Promise.resolve({}) }))

import { ApiError, OFFLINE } from '@/api/client'
import DoorView from '@/views/game/DoorView.vue'
import LevelsView from '@/views/game/LevelsView.vue'
import MyCardsView from '@/views/game/MyCardsView.vue'
import BattleView from '@/views/game/BattleView.vue'
import PackOpener from '@/components/game/PackOpener.vue'
import { CARDS } from '@/game/cards'
import { GAME } from '@/lib/copy'
import { todayIso } from '@/lib/dates'
import { parseLocal, useGameStore, LOCAL_VERSION } from '@/stores/game'
import { useMealsStore } from '@/stores/meals'
import { useUiStore } from '@/stores/ui'
import type { Card } from '@/api/cards'

const Stub = { template: '<div />' }
let router: Router
let w: VueWrapper | null = null
let frames: FrameRequestCallback[] = []
let clockMs = 0

function makeRouter(): Router {
  return createRouter({ history: createMemoryHistory(), routes: [
    { path: '/cards', name: 'cards', component: Stub },
    { path: '/cards/levels', name: 'cards-levels', component: Stub },
    { path: '/cards/mine', name: 'cards-mine', component: Stub },
    { path: '/cards/play/:level', name: 'cards-play', component: Stub },
    ...['today', 'log', 'history', 'chat', 'profile', 'categories', 'privacy', 'about'].map((n) => ({ path: `/${n}`, name: n, component: Stub })),
  ] })
}
async function view(component: object, path: string, props: Record<string, unknown> = {}): Promise<VueWrapper> {
  await router.push(path)
  w = mount(component, { props, attachTo: document.body, global: { plugins: [router] } })
  await flushPromises()
  return w
}
/** Τρέχει n καρέ των 16 ms (requestAnimationFrame ελεγχόμενο από το τεστ). */
async function run(n: number): Promise<void> {
  for (let i = 0; i < n; i++) {
    clockMs += 16
    const cbs = frames
    frames = []
    for (const cb of cbs) cb(clockMs)
  }
  await flushPromises()
}
const pack = (id: string, cards: string[] = [], opened = false): Card => ({ id, day: '2026-12-22', opened, cards })
const state = (cards: string[] = [], levels_open = 5, meals = 0, groups = 0) =>
  ({ levels_open, cards, today: { day: todayIso(), meals, groups } })
const body = (sel: string): HTMLElement | null => document.body.querySelector<HTMLElement>(sel)

beforeEach(() => {
  installDom()
  localStorage.clear()
  setActivePinia(createPinia())
  router = makeRouter()
  for (const f of Object.values(api)) f.mockReset()
  api.listCards.mockResolvedValue([])
  api.getGameState.mockResolvedValue(state())
  api.openCard.mockImplementation((id: string) => Promise.resolve(pack(id, [], true)))
  frames = []
  clockMs = performance.now()
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => { frames.push(cb); return frames.length })
  vi.stubGlobal('cancelAnimationFrame', () => {})
  useGameStore().useParticipant('p-1')
})
afterEach(() => { w?.unmount(); w = null; document.body.innerHTML = ''; vi.unstubAllGlobals() })

async function startBattle(level = 2): Promise<VueWrapper> {
  const v = await view(BattleView, `/cards/play/${level}`)
  await v.get('.go').trigger('click')
  await flushPromises()
  await run(60)                                  // πόρτα: ~0,7 s ως τη μάχη
  return v
}

describe('οδηγίες του παιχνιδιού', () => {
  it.each([
    ['πόρτα (S14)', DoorView, '/cards'],
    ['πίστες', LevelsView, '/cards/levels'],
    ['οι κάρτες μου', MyCardsView, '/cards/mine'],
    ['τράπουλα', BattleView, '/cards/play/2'],
    ['κλειδωμένη πίστα', BattleView, '/cards/play/40'],
  ])('«?» σε κάθε οθόνη: %s', async (_n, c, path) => {
    const v = await view(c, path)
    expect(v.find('[data-manual-button]').exists()).toBe(true)
    expect(body('[data-game-manual]')).toBeNull()
    await v.get('[data-manual-button]').trigger('click')
    await flushPromises()
    expect(body('[data-game-manual]')!.querySelectorAll('[data-manual-section]').length).toBeGreaterThanOrEqual(6)
    expect(useUiStore().helpOpen).toBe(false)
  })
  it('δείχνουν μόνο εχθρούς από πίστες που έχουν ανοίξει', async () => {
    api.getGameState.mockResolvedValue(state([], 5))
    const v = await view(LevelsView, '/cards/levels')
    await v.get('[data-manual-button]').trigger('click')
    await flushPromises()
    const names = [...document.body.querySelectorAll('[data-foe] b')].map((b) => b.textContent)
    expect(names).toContain('Μυρμήγκι')
    expect(names).not.toContain('Το Πράγμα στο Βάθος')
  })
  it('στη μάχη παγώνουν το ρολόι, και κλείνοντας συνεχίζει', async () => {
    const v = await startBattle()
    await run(60)
    await v.get('.hud [data-manual-button]').trigger('click')
    await run(5)
    const t = v.get('.clock').text()
    await run(300)
    expect(v.get('.clock').text()).toBe(t)
    ;(body('[data-game-manual]')!.closest('[role="dialog"]')!.querySelector('.close') as HTMLButtonElement).click()
    await flushPromises()
    await run(300)
    expect(v.get('.clock').text()).not.toBe(t)
  })
  it('η Βοήθεια παγώνει τη μάχη και κρύβει τον Ταπ από το ταμπλό (κανόνας 9)', async () => {
    const v = await startBattle()
    await run(120)
    const t1 = v.get('.clock').text()
    useUiStore().helpOpen = true
    await run(5)
    draw.mockClear()
    const before = v.get('.clock').text()
    await run(300)                                // 5 s με ανοιχτή Βοήθεια
    expect(v.get('.clock').text()).toBe(before)
    expect(draw.mock.calls.every((c) => c[1].showTap === false)).toBe(true)
    useUiStore().helpOpen = false
    await run(300)
    expect(v.get('.clock').text()).not.toBe(before)
    expect(t1).not.toBe('')
  })
  it('η παύση (visibilitychange) σταματά τη μάχη· «Ξαναπαίξε» από την παύση δεν μετρά ήττα', async () => {
    const v = await startBattle()
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' })
    document.dispatchEvent(new Event('visibilitychange'))
    await run(2)
    expect(v.find('.sheet').exists()).toBe(true)
    const t = v.get('.clock').text()
    await run(200)
    expect(v.get('.clock').text()).toBe(t)
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' })
    const again = v.findAll('.sheet button').find((b) => b.text() === 'Ξαναπαίξε')!
    await again.trigger('click')
    await flushPromises()
    expect(useGameStore().local.losses['2']).toBeUndefined()
  })
})

describe('κανόνας 10: η μάχη δεν στέλνει τίποτα', () => {
  it('καμία κλήση API ή fetch όσο παίζεται μια πίστα', async () => {
    const fetchSpy = vi.fn()
    vi.stubGlobal('fetch', fetchSpy)
    await startBattle()
    for (const f of Object.values(api)) f.mockClear()
    await run(600)                                 // 10 s μάχης
    expect(fetchSpy).not.toHaveBeenCalled()
    expect(api.openCard).not.toHaveBeenCalled()
    expect(api.getGameState).not.toHaveBeenCalled()
    expect(api.listCards).not.toHaveBeenCalled()
  })
  it('νίκη και ήττα μένουν στη συσκευή· η νίκη δεν δίνει κάρτες (κανόνας 6)', async () => {
    const game = useGameStore()
    game.local.server = { levels_open: 5, cards: ['tomato'], today: null }
    game.recordWin(2, 3)
    game.recordLoss(3)
    expect(game.owned).toEqual(['tomato'])
    expect(game.local.lids['2']).toBe(3)
    game.recordWin(2, 1)
    expect(game.local.lids['2']).toBe(3)            // τίποτα δεν αφαιρείται ποτέ
    expect(api.openCard).not.toHaveBeenCalled()
  })
})

describe('M03 πακέτο', () => {
  const click = async (sel: string): Promise<void> => { body(sel)!.click(); await flushPromises(); await new Promise((r) => setTimeout(r, 5)); await flushPromises() }
  beforeEach(() => { useUiStore().reduceMotion = true })

  it('δύο πακέτα σε ένα σακουλάκι: open μία φορά το καθένα, οι κάρτες μία μία, η τελεία σβήνει', async () => {
    const meals = useMealsStore()
    const game = useGameStore()
    game.local.server = { levels_open: 5, cards: ['onion'], today: null }
    const packs = [pack('b', ['corn']), { ...pack('a', ['tomato']), day: '2026-12-21' }, { ...pack('c'), day: '2026-12-20' }]
    meals.cards = packs
    api.listCards.mockResolvedValue(packs.map((d) => ({ ...d, opened: true })))
    api.getGameState.mockResolvedValue(state(['onion', 'corn', 'tomato']))
    expect(meals.unopenedCards).toBe(3)
    await view(PackOpener, '/cards', { open: true, packs })
    await click('[data-pack-open]')
    expect(body('[data-pack-step]')!.dataset.packStep).toBe('card')
    expect(body('[data-pack-card]')!.textContent).toContain('Ντομάτα')     // με τη σειρά των ημερών
    expect(document.body.textContent).toContain('Νέα ασυνήθιστη κάρτα!')     // η Ντομάτα είναι στην πρώτη ομάδα
    await click('[data-pack-next]')
    expect(body('[data-pack-card]')!.textContent).toContain('Καλαμπόκι')
    await click('[data-pack-next]')
    expect(w!.emitted('close')).toHaveLength(1)
    expect(api.openCard.mock.calls.map((c) => c[0]).sort()).toEqual(['a', 'b', 'c'])
    expect(meals.unopenedCards).toBe(0)
    expect([...game.owned].sort()).toEqual(['corn', 'onion', 'tomato'])
    await game.openPacks(packs)                     // δεύτερο άνοιγμα: τίποτα δεν ξαναμετρά
    expect(api.openCard).toHaveBeenCalledTimes(3)
    expect([...game.owned].sort()).toEqual(['corn', 'onion', 'tomato'])
  })
  it('άδειο: «Έλα πάλι αύριο», καμία κάρτα', async () => {
    const packs = [pack('a')]
    useMealsStore().cards = packs
    api.listCards.mockResolvedValue([{ ...packs[0], opened: true }])
    await view(PackOpener, '/cards', { open: true, packs })
    await click('[data-pack-open]')
    expect(body('#pack-title')!.textContent).toBe('Έλα πάλι αύριο')
    expect(body('[data-pack-card]')).toBeNull()
    expect(api.openCard).toHaveBeenCalledTimes(1)
    await click('[data-pack-done]')
    expect(w!.emitted('close')).toHaveLength(1)
  })
  it('με κίνηση: σκίζεται, βγαίνει η κάρτα κλειστή, γυρίζει· κλείσιμο στη μέση δεν χάνει κάρτα', async () => {
    useUiStore().reduceMotion = false
    api.openCard.mockReturnValue(new Promise(() => {}))              // ο server δεν έχει απαντήσει ακόμα
    vi.useFakeTimers()
    try {
      const packs = [pack('a', ['tomato'])]
      useMealsStore().cards = packs
      await view(PackOpener, '/cards', { open: true, packs })
      body('[data-pack-open]')!.click()
      await flushPromises()
      expect(body('[data-pack-step]')!.dataset.packStep).toBe('tear')
      expect(useGameStore().owned).toEqual(['tomato'])          // ήδη σωσμένη, πριν φανεί
      await vi.advanceTimersByTimeAsync(960)
      expect(body('[data-pack-step]')!.dataset.packStep).toBe('card')
      expect(body('.flip--on')).toBeNull()
      await vi.advanceTimersByTimeAsync(400)
      expect(body('.flip--on')).not.toBeNull()
    } finally { vi.useRealTimers() }
  })
  it('εκτός σύνδεσης: μετρά αμέσως, η τελεία σβήνει, το open ξαναδοκιμάζεται μετά', async () => {
    const meals = useMealsStore()
    const game = useGameStore()
    const packs = [pack('a', ['tomato']), pack('b', ['egg'])]
    meals.cards = packs
    api.openCard.mockRejectedValue(new ApiError(OFFLINE, 'offline'))
    api.getGameState.mockRejectedValue(new ApiError(OFFLINE, 'offline'))
    await game.openPacks(packs)
    expect(game.local.pending.map((p) => p.id)).toEqual(['a', 'b'])
    expect(game.owned).toEqual(['tomato', 'egg'])
    expect(meals.unopenedCards).toBe(0)
    expect(game.unopened).toHaveLength(0)
    api.openCard.mockReset()
    api.openCard.mockImplementation((id: string) => Promise.resolve(pack(id, [], true)))
    api.listCards.mockResolvedValue(packs.map((d) => ({ ...d, opened: true })))
    api.getGameState.mockResolvedValue(state(['tomato', 'egg']))
    await game.flush()
    expect(api.openCard).toHaveBeenCalledTimes(2)
    expect(game.local.pending).toEqual([])
    expect(game.owned).toEqual(['tomato', 'egg'])
  })
  it('διακοπή στη μέση (η εφαρμογή κλείνει): τα εκκρεμή σώζονται, κανένα πακέτο δεν μετρά δύο φορές', async () => {
    const game = useGameStore()
    const meals = useMealsStore()
    const packs = [pack('a', ['tomato']), pack('b', ['corn'])]
    meals.cards = packs
    let resolveFirst: (v: Card) => void = () => {}
    api.openCard.mockImplementationOnce(() => new Promise<Card>((r) => { resolveFirst = r }))
    void game.openPacks(packs)
    // «κλείνει» πριν απαντήσει ο server: νέα συνεδρία από το localStorage
    const saved = parseLocal(localStorage.getItem('pyramid.game.v1.p-1'))
    expect(saved.pending).toEqual([{ id: 'a', cards: ['tomato'] }, { id: 'b', cards: ['corn'] }])
    setActivePinia(createPinia())
    const g2 = useGameStore()
    g2.useParticipant('p-1')
    useMealsStore().cards = packs
    expect(g2.owned).toEqual(['tomato', 'corn'])
    // Ο server είχε προλάβει να ανοίξει το a: το refresh το βγάζει από τα εκκρεμή, η τιμή του server το περιέχει
    api.listCards.mockResolvedValue([{ ...packs[0], opened: true }, packs[1]])
    api.getGameState.mockResolvedValue(state(['tomato']))
    await g2.refresh()
    expect(g2.local.pending.map((p) => p.id)).toEqual(['b'])
    expect(g2.owned).toEqual(['tomato', 'corn'])
    resolveFirst(pack('a', [], true))
  })
  it('η πόρτα: με κλειστό πακέτο το κουμπί είναι ενεργό, χωρίς χρόνο, και ανοίγει το πακέτο μόνο αν πατηθεί', async () => {
    useMealsStore().cards = [pack('a')]
    api.listCards.mockResolvedValue([pack('a')])
    const v = await view(DoorView, '/cards')
    expect(body('[data-pack-open]')).toBeNull()
    expect(v.get<HTMLButtonElement>('[data-pack-button]').element.disabled).toBe(false)
    expect(v.find('[data-pack-timer]').exists()).toBe(false)
    await click('[data-pack-button]')
    expect(body('[data-pack-open]')).not.toBeNull()
  })
  it('η πόρτα: αφού άνοιξε, το κουμπί είναι ανενεργό και ο χρόνος μετρά ως το επόμενο· στο μηδέν ξαναρωτά τον server', async () => {
    vi.useFakeTimers()
    try {
      const at = (ms: number) => new Date(Date.now() + ms).toISOString()
      api.listCards.mockResolvedValue([pack('a', [], true)])
      api.getGameState.mockResolvedValue({ ...state(), next_pack_at: at((5 * 3600 + 7 * 60 + 9) * 1000) })
      const v = await view(DoorView, '/cards')
      const btn = v.get<HTMLButtonElement>('[data-pack-button]')
      expect(btn.element.disabled).toBe(true)
      expect(v.get('.next').text().replace(/\s+/g, ' ')).toBe('Νέο πακέτο σε: 05:07:09')
      await vi.advanceTimersByTimeAsync(10_000)
      expect(v.get('[data-pack-timer]').text()).toBe('05:06:59')
      expect(api.getGameState).toHaveBeenCalledTimes(1)
      api.listCards.mockResolvedValue([pack('b'), pack('a', [], true)])
      api.getGameState.mockResolvedValue({ ...state(), next_pack_at: at(30 * 3600_000) })
      vi.setSystemTime(Date.now() + (5 * 3600 + 6 * 60 + 58) * 1000)      // άλμα, όχι 18.000 χτύποι του ρολογιού
      await vi.advanceTimersByTimeAsync(5000)
      await flushPromises()
      expect(api.getGameState).toHaveBeenCalledTimes(2)             // μία φορά, όχι κάθε δευτερόλεπτο
      expect(btn.element.disabled).toBe(false)
      expect(v.find('[data-pack-timer]').exists()).toBe(false)
    } finally { vi.useRealTimers() }
  })
  it('η πόρτα: χωρίς γνωστό χρόνο (πρώτη φορά εκτός σύνδεσης) δεν δείχνει ψεύτικο', async () => {
    api.getGameState.mockRejectedValue(new ApiError(OFFLINE, 'offline'))
    const v = await view(DoorView, '/cards')
    expect(v.find('[data-pack-timer]').exists()).toBe(false)
    expect(v.get<HTMLButtonElement>('[data-pack-button]').element.disabled).toBe(true)
  })
})

describe('πόρτα: σαφείς οδηγίες και το αυριανό πακέτο', () => {
  it('τέσσερα βήματα, και ο μετρητής δείχνει τα σημερινά γεύματα και ομάδες', async () => {
    api.getGameState.mockResolvedValue(state([], 5, 2, 3))
    const v = await view(DoorView, '/cards')
    expect(v.findAll('.howto li')).toHaveLength(4)
    expect(v.get('.howto').text()).toMatch(/Όσο περισσότερα γεύματα καταγράφεις και όσο περισσότερες ομάδες τροφίμων/)
    expect(v.findAll('[data-meter="meals"] .on')).toHaveLength(2)
    expect(v.findAll('[data-meter="groups"] .on')).toHaveLength(3)
    expect(v.get('.tomorrow').text()).toContain(GAME.door.tomorrow_some)
  })
  it('χωρίς γεύμα σήμερα, και με όλα στο όριο', async () => {
    const v = await view(DoorView, '/cards')
    expect(v.get('.tomorrow').text()).toContain(GAME.door.tomorrow_none)
    useGameStore().local.server = { levels_open: 5, cards: [], today: { day: todayIso(), meals: 4, groups: 5 } }
    await flushPromises()
    expect(v.get('.tomorrow').text()).toContain(GAME.door.tomorrow_full)
  })
  it('γεμάτη συλλογή: κανένα «αυριανό πακέτο», λέει ότι τις έχει όλες', async () => {
    const all = CARDS.filter((c) => c.set > 0).map((c) => c.id)
    api.getGameState.mockResolvedValue(state(all, 70, 2, 3))
    const v = await view(DoorView, '/cards')
    expect(useGameStore().complete).toBe(true)
    expect(v.get('.tomorrow').text()).toBe(GAME.door.complete + GAME.door.complete_text)
    expect(v.findAll('[data-meter]')).toHaveLength(0)
    expect(v.find('[data-pack-panel]').exists()).toBe(false)
  })
  it('τα χθεσινά δεν φαίνονται ως σημερινά', async () => {
    useGameStore().local.server = { levels_open: 5, cards: [], today: { day: '2020-01-01', meals: 4, groups: 5 } }
    expect(useGameStore().today).toBeNull()
  })
})

describe('πίστες: τρεις καρτέλες', () => {
  it.each([[5, 'day', 5], [40, 'night', 12], [60, 'freezer', 4]] as const)('με %i ανοιχτές ανοίγει στη σωστή (%s)', async (n, tab, open) => {
    api.getGameState.mockResolvedValue(state([], n))
    useGameStore().local.server = { levels_open: n, cards: [], today: null }
    const v = await view(LevelsView, '/cards/levels')
    expect(v.findAll('[role="tab"]').map((t) => t.text())).toEqual(['Μέρα', 'Νύχτα', 'Κατάψυξη'])
    expect(v.get('[aria-selected="true"]').attributes('id')).toBe(`tab-${tab}`)
    expect(v.findAll('.lvl')).toHaveLength(28)
    expect(v.findAll('.lvl:not(.lvl--locked)')).toHaveLength(open)
  })
  it('η Κατάψυξη είναι κλειδωμένη στην αρχή και εξηγεί γιατί', async () => {
    const v = await view(LevelsView, '/cards/levels')
    await v.get('#tab-freezer').trigger('click')
    expect(v.findAll('.lvl--locked')).toHaveLength(28)
    expect(v.get('.comp').text()).toContain(GAME.levels.world_locked.freezer)
  })
})

describe('stores/game: τοπική κατάσταση', () => {
  it('κλειδί ανά συμμετέχοντα (sub), ποτέ το κλειδί πρόσβασης· άλλος συμμετέχων δεν βλέπει τίποτα', () => {
    const game = useGameStore()
    game.setDeck(['olives'])
    expect(localStorage.getItem('pyramid.game.v1.p-1')).toContain('olives')
    game.useParticipant('p-2')
    expect(game.local.deck).toEqual([])
    game.useParticipant('p-1')
    expect(game.local.deck).toEqual(['olives'])
  })
  it('η Έξοδος κρατά το παιχνίδι· είσοδος άλλου συμμετέχοντα σβήνει το προηγούμενο', () => {
    const game = useGameStore()
    game.forgetOthers('p-1')
    game.setDeck(['feta'])
    game.useParticipant(null)                       // έξοδος
    expect(localStorage.getItem('pyramid.game.v1.p-1')).toContain('feta')
    game.forgetOthers('p-1')                        // ξανά ο ίδιος
    expect(localStorage.getItem('pyramid.game.v1.p-1')).toContain('feta')
    game.forgetOthers('p-9')                        // άλλος (π.χ. μετά από ανάκληση του προηγούμενου)
    expect(localStorage.getItem('pyramid.game.v1.p-1')).toBeNull()
  })
  it('ασφαλής ανάγνωση: χαλασμένο JSON, άλλη έκδοση, λάθος τύποι', () => {
    expect(parseLocal('{oops').lids).toEqual({})
    expect(parseLocal(JSON.stringify({ v: 99, deck: ['x'] })).deck).toEqual([])
    const p = parseLocal(JSON.stringify({ v: LOCAL_VERSION, server: { levels_open: 6, cards: ['corn', 4], today: 'bad' }, lids: { 1: 2, 2: -1 }, mute: 'yes',
      pending: [{ id: 'a', cards: ['tomato', 4] }, { id: 'a', cards: [] }, { id: 3 }] }))
    expect(p.server).toEqual({ levels_open: 6, cards: ['corn'], today: null })
    expect(p.lids).toEqual({ 1: 2 })
    expect(p.mute).toBe(false)
    expect(p.pending).toEqual([{ id: 'a', cards: ['tomato'] }])
    expect(parseLocal(JSON.stringify({ v: 2, deck: ['olives'], server: { levels_open: 9, cards: { corn: 2 } } })).server).toBeNull()   // παλιά έκδοση με αντίτυπα
    expect(parseLocal(JSON.stringify({ v: 1, deck: ['olives'], server: { levels_open: 9, ice_total: 40 } })).deck).toEqual([])   // παλιά έκδοση με παγάκια
  })
  it('οι κάρτες μου: κλειδωμένες χωρίς όνομα, οι δικές του χωρίς επίπεδα', async () => {
    api.getGameState.mockResolvedValue(state(['tomato']))
    const v = await view(MyCardsView, '/cards/mine')
    expect(v.findAll('.tb')).toHaveLength(4)
    expect(v.findAll('.tile--locked')).toHaveLength(23)
    expect(v.get('[aria-label^="Ντομάτα. "]').text()).toBe('Ντομάτα5')
    expect(v.text()).not.toMatch(/επίπεδο|διπλή/i)
    expect(v.get('.have').text()).toContain('Έχεις 4 από 27')
    expect(v.findAll('[data-tier]').map((s) => s.get('h2').text())).toEqual(['Αρχικές3 από 3', 'Ασυνήθιστες1 από 8', 'Σπάνιες0 από 8', 'Επικές0 από 8'])
    // Η βαθμίδα δεν φαίνεται μόνο με χρώμα: ένας, δύο ή τρεις ρόμβοι
    expect(v.findAll('[data-tier]').map((s) => s.findAll('h2 .gem').length)).toEqual([0, 1, 2, 3])
    expect(v.get('[aria-label^="Ντομάτα. "]').findAll('.gem')).toHaveLength(1)
    expect(v.findAll('[data-tier="3"] .tile--locked.tile--t3')).toHaveLength(8)
  })
})
