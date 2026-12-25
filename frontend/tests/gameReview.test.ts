// @vitest-environment jsdom
// Fridge Fight, έλεγχος κώδικα και προσβασιμότητα (Φάση 5): αγώνας refresh / open χωρίς να χάνονται κάρτες, προσφορά
// Βοήθειας (απόφαση 17), πληκτρολόγιο στο μενού του φαγητού, εστίαση στα φύλλα της μάχης, αποτυχία φόρτωσης εικόνων.
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'

const api = vi.hoisted(() => ({ listCards: vi.fn(), getGameState: vi.fn(), openCard: vi.fn() }))
vi.mock('@/api/cards', () => api)
vi.mock('@/game/render/renderer', () => ({ Renderer: class { resize(): void {} draw(): void {} } }))
const load = vi.hoisted(() => vi.fn())
vi.mock('@/game/render/assets', () => ({ loadBattleAssets: load }))

import type { Card, GameState } from '@/api/cards'
import BattleView from '@/views/game/BattleView.vue'
import LevelsView from '@/views/game/LevelsView.vue'
import { GAME } from '@/lib/copy'
import { gameDev, devCommand } from '@/lib/gameDev'
import { useGameStore } from '@/stores/game'
import { useMealsStore } from '@/stores/meals'

const Stub = { template: '<div />' }
let router: Router
let w: VueWrapper | null = null
let frames: FrameRequestCallback[] = []
let clockMs = 0
const pack = (id: string, cards: string[] = [], opened = false): Card => ({ id, day: '2026-12-22', opened, cards })
const state = (cards: string[] = [], levels_open = 5): GameState =>
  ({ levels_open, cards, today: { day: '2026-12-25', meals: 0, groups: 0 } })
const defer = <T>() => { let resolve!: (v: T) => void; const promise = new Promise<T>((r) => { resolve = r }); return { promise, resolve } }

async function run(n: number): Promise<void> {
  for (let i = 0; i < n; i++) { clockMs += 16; const cbs = frames; frames = []; for (const cb of cbs) cb(clockMs) }
  await flushPromises()
}
async function view(component: object, path: string): Promise<VueWrapper> {
  await router.push(path)
  w = mount(component, { attachTo: document.body, global: { plugins: [router] } })
  await flushPromises()
  return w
}
async function startBattle(level = 5): Promise<VueWrapper> {
  const v = await view(BattleView, `/cards/play/${level}`)
  await v.get('.go').trigger('click')
  await flushPromises()
  await run(60)
  return v
}
async function endBattle(how: 'win' | 'lose'): Promise<void> { devCommand(how); await flushPromises(); await run(110) }
const button = (v: VueWrapper, text: string) => v.findAll('button').find((b) => b.text() === text)!

beforeEach(() => {
  installDom()
  localStorage.clear()
  setActivePinia(createPinia())
  router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/cards', name: 'cards', component: Stub }, { path: '/cards/levels', name: 'cards-levels', component: Stub },
    { path: '/cards/mine', name: 'cards-mine', component: Stub }, { path: '/cards/play/:level', name: 'cards-play', component: Stub }] })
  for (const f of Object.values(api)) f.mockReset()
  load.mockReset().mockResolvedValue({})
  api.listCards.mockResolvedValue([])
  api.getGameState.mockResolvedValue(state([], 9))
  api.openCard.mockImplementation((id: string) => Promise.resolve(pack(id, [], true)))
  frames = []
  clockMs = performance.now()
  gameDev.speed = 1
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => { frames.push(cb); return frames.length })
  vi.stubGlobal('cancelAnimationFrame', () => {})
  useGameStore().useParticipant('p-1')
})
afterEach(() => { w?.unmount(); w = null; document.body.innerHTML = ''; vi.unstubAllGlobals() })

describe('refresh και open ταυτόχρονα: οι κάρτες δεν χάνονται και δεν μετρούν διπλά', () => {
  const total = (game: ReturnType<typeof useGameStore>): number => game.owned.length

  it('το πακέτο ανοίγει ενώ τρέχει ακόμα το refresh της πόρτας: η παλιά απάντηση αγνοείται', async () => {
    const game = useGameStore()
    const packs = [pack('a', ['tomato'])]
    useMealsStore().cards = packs
    game.local.server = { levels_open: 5, cards: ['corn', 'onion'], today: null }
    const st = defer<GameState>()
    const cs = defer<Card[]>()
    api.getGameState.mockReset().mockReturnValueOnce(st.promise).mockResolvedValue(state(['corn', 'onion', 'tomato']))
    api.listCards.mockReset().mockReturnValueOnce(cs.promise).mockResolvedValue([{ ...packs[0], opened: true }])
    const slow = game.refresh()
    useMealsStore().cards = packs
    const opening = game.openPacks(packs)
    const seen: number[] = []
    game.$subscribe(() => { seen.push(total(game)) }, { flush: 'sync' })
    await opening
    st.resolve(state(['corn', 'onion']))                                // απάντηση ΠΡΙΝ από το open
    cs.resolve(packs)
    await slow
    await flushPromises()
    expect(new Set(seen)).toEqual(new Set([3]))
    expect(game.owned).toEqual(['corn', 'onion', 'tomato'])
    expect(useMealsStore().unopenedCards).toBe(0)
  })
  it('refresh ενώ στέλνεται το open: περιμένει, δεν μετρά διπλά ούτε λιγότερα', async () => {
    const game = useGameStore()
    const packs = [pack('a', ['tomato', 'egg'])]
    useMealsStore().cards = packs
    game.local.server = { levels_open: 5, cards: ['corn', 'onion'], today: null }
    const op = defer<Card>()
    api.openCard.mockReset().mockReturnValueOnce(op.promise)
    api.listCards.mockResolvedValue([{ ...packs[0], opened: true }])   // ο server το έχει ήδη ανοίξει
    api.getGameState.mockResolvedValue(state(['corn', 'onion', 'tomato', 'egg']))
    const totals: number[] = []
    const opening = game.openPacks(packs)
    game.$subscribe(() => { totals.push(total(game)) }, { flush: 'sync' })
    const r = game.refresh()
    await flushPromises()
    op.resolve({ ...packs[0], opened: true })
    await Promise.all([opening, r])
    await flushPromises()
    expect(total(game)).toBe(4)
    expect(totals.filter((t) => t !== 4)).toEqual([])
  })
  it('πακέτο που μπαίνει ενώ στέλνεται ένα άλλο στέλνεται κι αυτό, χωρίς νέα αφορμή', async () => {
    const game = useGameStore()
    const packs = [pack('a'), pack('b')]
    useMealsStore().cards = packs
    api.listCards.mockResolvedValue(packs.map((d) => ({ ...d, opened: true })))
    const op = defer<Card>()
    api.openCard.mockReset().mockReturnValueOnce(op.promise).mockResolvedValue(pack('b', [], true))
    const first = game.openPacks([packs[0]])
    const second = game.openPacks([packs[1]])
    op.resolve({ ...packs[0], opened: true })
    await Promise.all([first, second])
    expect(api.openCard.mock.calls.map((c) => c[0])).toEqual(['a', 'b'])
    expect(game.local.pending).toEqual([])
  })
  it('αλλαγή συμμετέχοντα πριν απαντήσει ο server: η απάντηση του προηγούμενου δεν γράφεται στον επόμενο', async () => {
    const game = useGameStore()
    const st = defer<GameState>()
    api.getGameState.mockReset().mockReturnValueOnce(st.promise)
    const r = game.refresh()
    game.useParticipant('p-2')
    st.resolve(state(['tomato'], 40))
    expect(await r).toBe(false)
    expect(game.local.server).toBeNull()
  })
})

describe('ήττα', () => {
  it('κάθε ήττα προτείνει καταγραφή, άλλα φαγητά και «αύριο»· η νίκη όχι', async () => {
    const v = await startBattle(5)
    for (let i = 0; i < 2; i++) {
      await endBattle('lose')
      expect(v.get('[data-lose-hint]').text()).toBe(GAME.end.lose_hint)
      await button(v, 'Ξαναπαίξε').trigger('click')
      await flushPromises()
      await run(60)
    }
    await endBattle('win')
    expect(v.find('.sheet').exists()).toBe(true)
    expect(v.find('[data-lose-hint]').exists()).toBe(false)
  })
})

describe('προσφορά Βοήθειας μετά από 3 ήττες (απόφαση 17)', () => {
  it.each(['Ναι', 'Όχι, το έχω'])('«%s» στο φύλλο ήττας μηδενίζει τον μετρητή', async (answer) => {
    const game = useGameStore()
    game.local.losses = { 5: 2 }
    const v = await startBattle(5)
    await endBattle('lose')
    expect(game.local.losses['5']).toBe(3)
    await button(v, answer).trigger('click')
    await flushPromises()
    expect(game.local.losses['5']).toBeUndefined()
  })
  it('σκέτο «Ξαναπαίξε» πριν από την τρίτη ήττα δεν τον πειράζει', async () => {
    const game = useGameStore()
    const v = await startBattle(5)
    await endBattle('lose')
    await button(v, 'Ξαναπαίξε').trigger('click')
    expect(game.local.losses['5']).toBe(1)
  })
})

describe('προσβασιμότητα της μάχης', () => {
  it('Enter πάνω σε κουμπί του ταμπλό («Βγάλ\' το») δεν το τρώει το ταμπλό', async () => {
    const v = await startBattle(5)
    const board = v.get('.board')
    await v.get('[aria-keyshortcuts="1"]').trigger('click', { detail: 0 })
    await board.trigger('keydown', { key: 'Enter' })               // τοποθέτηση στον κέρσορα
    await run(2)
    await board.trigger('keydown', { key: 'Enter' })               // μενού του φαγητού
    await run(2)
    expect(v.findAll('.pop button')).toHaveLength(1)                // μόνο «Βγάλ' το»: κανένα δυνάμωμα
    const remove = v.get('.pop button')
    const e = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })
    remove.element.dispatchEvent(e)
    expect(e.defaultPrevented).toBe(false)
    ;(remove.element as HTMLButtonElement).focus()
    await remove.trigger('click')
    await run(2)
    expect(v.find('.pop').exists()).toBe(false)
    expect(document.activeElement).toBe(board.element)              // η εστίαση δεν χάνεται
  })
  it('παύση: εστίαση στο φύλλο, το ταμπλό από κάτω ανενεργό, Tab μένει μέσα, Esc συνεχίζει', async () => {
    const v = await startBattle(5)
    await v.get('[aria-label="Παύση"]').trigger('click')
    await flushPromises()
    const sheet = v.get('.sheet').element as HTMLElement
    expect(sheet.contains(document.activeElement)).toBe(true)
    expect(v.get('.g').attributes('inert')).toBeDefined()
    const items = [...sheet.querySelectorAll<HTMLElement>('button')]
    items[items.length - 1].focus()
    await v.get('.sheet').trigger('keydown', { key: 'Tab' })
    expect(document.activeElement).toBe(items[0])
    await v.get('.sheet').trigger('keydown', { key: 'Escape' })
    await flushPromises()
    expect(v.find('.sheet').exists()).toBe(false)
    expect(document.activeElement).toBe(v.get('.board').element)
  })
  it('τέλος: το φύλλο παίρνει την εστίαση· το Esc δεν το κλείνει', async () => {
    const v = await startBattle(5)
    await endBattle('win')
    const sheet = v.get('.sheet')
    expect(sheet.element.contains(document.activeElement)).toBe(true)
    await sheet.trigger('keydown', { key: 'Escape' })
    expect(v.find('.sheet').exists()).toBe(true)
  })
  it('αν δεν φορτώσουν οι εικόνες (εκτός σύνδεσης χωρίς cache), γυρίζει στην τράπουλα αντί για άδειο ταμπλό', async () => {
    load.mockRejectedValueOnce(new Error('image'))
    const v = await view(BattleView, '/cards/play/5')
    await v.get('.go').trigger('click')
    await flushPromises()
    expect(v.find('.picker').exists()).toBe(true)
    await v.get('.go').trigger('click')                             // ξανά: τώρα φορτώνουν
    await flushPromises()
    expect(v.find('.board').exists()).toBe(true)
  })
  it('καρτέλες κόσμων: βελάκια, κυκλικά, και ένα μόνο tab stop', async () => {
    const v = await view(LevelsView, '/cards/levels')
    const tabs = v.findAll('[role="tab"]')
    expect(tabs.map((t) => t.attributes('tabindex'))).toEqual(['0', '-1', '-1'])
    await tabs[0].trigger('keydown', { key: 'ArrowRight' })
    await flushPromises()
    expect(tabs[1].attributes('aria-selected')).toBe('true')
    expect(document.activeElement).toBe(tabs[1].element)
    await tabs[1].trigger('keydown', { key: 'ArrowRight' })
    await tabs[2].trigger('keydown', { key: 'ArrowRight' })
    await flushPromises()
    expect(tabs[0].attributes('aria-selected')).toBe('true')
  })
})
