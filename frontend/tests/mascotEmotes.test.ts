// @vitest-environment jsdom
// Ταπ: κρυφά emotes (docs/mascot.md, κανόνας 6). Μόνο τοπικά: καμία κλήση δικτύου, κανένα audit, καμία αποθήκευση,
// καμία ανταμοιβή· cooldown 2 s· ποτέ όσο τρέχει one-shot ή με «μειωμένη κίνηση».
import { mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import TapMascot from '@/components/mascot/TapMascot.vue'
import { EMOTE_COOLDOWN_MS } from '@/components/mascot/tapStates'
import { useUiStore } from '@/stores/ui'
import { useMealsStore } from '@/stores/meals'

function media(matching: string[]) {
  window.matchMedia = (query: string) => ({
    matches: matching.includes(query), media: query, onchange: null,
    addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
  }) as unknown as MediaQueryList
}
const HOVER = '(hover: hover)'
const REDUCE = '(prefers-reduced-motion: reduce)'
const QUIET = () => 0.5          // καμία μπάλα (0.5 ≥ 1/50)

let w: VueWrapper | null = null
const tap = (props: Record<string, unknown> = {}) => (w = mount(TapMascot, { props: { state: 'idle', rng: QUIET, ...props }, attachTo: document.body }))
const el = () => w!.get('[data-tap]')
const attr = (k: string) => el().attributes(k)
async function press(type = 'mouse', holdMs = 60, move = 0): Promise<void> {
  await el().trigger('pointerdown', { pointerType: type, clientX: 50, clientY: 50 })
  if (move) await el().trigger('pointermove', { pointerType: type, clientX: 50 + move, clientY: 50 })
  vi.advanceTimersByTime(holdMs)
  await el().trigger('pointerup', { pointerType: type, clientX: 50 + move, clientY: 50 })
  await nextTick()
}

beforeEach(() => { vi.useFakeTimers(); media([]); setActivePinia(createPinia()) })
afterEach(() => { w?.unmount(); w = null; vi.useRealTimers(); vi.restoreAllMocks() })

describe('emotes', () => {
  it('πάτημα: κρυφοκοιτάζει (καπάκι μισάνοιχτο, κοιτάζει πάνω) για 600 ms', async () => {
    tap(); await nextTick()
    await press()
    expect(attr('data-emote')).toBe('peek')
    expect(attr('data-lid')).toBe('ajar')
    expect(attr('data-face')).toBe('look-up')
    vi.advanceTimersByTime(600); await nextTick()
    expect(attr('data-emote')).toBe('')
    expect(attr('data-lid')).toBe('closed')
  })

  it('cooldown 2 s ανάμεσα στα emotes', async () => {
    tap(); await nextTick()
    await press()
    vi.advanceTimersByTime(900); await nextTick()                    // το peek τελείωσε, ~1 s από την αρχή
    await press()
    expect(attr('data-emote')).toBe('')
    vi.advanceTimersByTime(EMOTE_COOLDOWN_MS); await nextTick()
    await press()
    expect(attr('data-emote')).toBe('peek')
  })

  it('3 πατήματα μέσα σε 600 ms: ζάλη για 900 ms, και μετά cooldown', async () => {
    tap(); await nextTick()
    await press('mouse', 50)
    await press('mouse', 50)
    await press('mouse', 50)
    expect(attr('data-emote')).toBe('dizzy')
    expect(attr('data-face')).toBe('dizzy')
    expect(el().classes()).toContain('tap--emote-dizzy')
    vi.advanceTimersByTime(899); await nextTick()
    expect(attr('data-emote')).toBe('dizzy')
    vi.advanceTimersByTime(1); await nextTick()
    expect(attr('data-emote')).toBe('')
    await press()                                                       // μέσα στο cooldown της ζάλης
    expect(attr('data-emote')).toBe('')
  })

  it('3 αργά πατήματα (> 600 ms) δεν φέρνουν ζάλη', async () => {
    tap(); await nextTick()
    await press('mouse', 50)
    vi.advanceTimersByTime(300); await press('mouse', 50)
    vi.advanceTimersByTime(300); await press('mouse', 50)
    expect(attr('data-emote')).not.toBe('dizzy')
  })

  it('παρατεταμένο πάτημα με το δάχτυλο ≥ 500 ms: σσσ· με κίνηση > 10 px ή με ποντίκι: τίποτα', async () => {
    tap(); await nextTick()
    await el().trigger('pointerdown', { pointerType: 'touch', clientX: 50, clientY: 50 })
    vi.advanceTimersByTime(499); await nextTick()
    expect(attr('data-emote')).toBe('')
    vi.advanceTimersByTime(1); await nextTick()
    expect(attr('data-emote')).toBe('shh')
    expect(attr('data-face')).toBe('shh')
    await el().trigger('pointerup', { pointerType: 'touch' }); await nextTick()
    expect(attr('data-emote')).toBe('shh')                               // το σήκωμα δεν μετρά ως πάτημα
    w!.unmount()

    tap(); await nextTick()
    await press('touch', 600, 11)
    expect(attr('data-emote')).toBe('')
    w!.unmount()

    tap(); await nextTick()
    await press('mouse', 600)
    expect(attr('data-emote')).toBe('')
  })

  it('σπάνια (1/50): η μπάλα βγαίνει από το καπάκι', async () => {
    tap({ rng: () => 0.01 }); await nextTick()
    await press()
    expect(w!.find('.tap-ball').exists()).toBe(true)
    w!.unmount()
    tap({ rng: () => 0.03 }); await nextTick()
    await press()
    expect(w!.find('.tap-ball').exists()).toBe(false)
  })

  it('desktop με hover: τα μάτια ακολουθούν τον δείκτη, έως ±6 px· χωρίς hover όχι', async () => {
    media([HOVER])
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue(
      { left: 0, top: 0, width: 160, height: 160, right: 160, bottom: 160, x: 0, y: 0, toJSON: () => ({}) } as DOMRect)
    tap(); await nextTick()
    const ev = new MouseEvent('pointermove', { clientX: 5000, clientY: -5000 })
    Object.defineProperty(ev, 'pointerType', { value: 'mouse' })
    window.dispatchEvent(ev)
    vi.advanceTimersByTime(20); await nextTick()
    const [x, y] = w!.get('.tap-face').attributes('transform')!.match(/-?[\d.]+/g)!.map(Number)
    expect(x).toBeGreaterThan(0); expect(y).toBeLessThan(0)
    expect(Math.abs(x)).toBeLessThanOrEqual(6); expect(Math.abs(y)).toBeLessThanOrEqual(6)
    w!.unmount()

    media([])
    tap(); await nextTick()
    window.dispatchEvent(ev)
    vi.advanceTimersByTime(20); await nextTick()
    expect(w!.get('.tap-face').attributes('transform')).toBe('translate(0 0)')
  })

  it('κανένα emote όσο τρέχει one-shot (εκεί το πάτημα κάνει skip) ή με μειωμένη κίνηση', async () => {
    const done = vi.fn()
    w = mount(TapMascot, { props: { state: 'save', rng: () => 0.9, onDone: done } })
    await nextTick(); vi.advanceTimersByTime(100)
    await el().trigger('pointerdown', { pointerType: 'mouse' })
    await el().trigger('pointerup', { pointerType: 'mouse' }); await nextTick()
    expect(done).toHaveBeenCalledTimes(1)
    expect(attr('data-emote')).toBe('')
    w.unmount()

    media([REDUCE, HOVER])
    tap(); await nextTick()
    await press()
    await press('touch', 700)
    expect(attr('data-emote')).toBe('')
  })

  it('το σήμα (avatar) δεν έχει emotes', async () => {
    tap({ variant: 'mark', size: 44 }); await nextTick()
    await press()
    expect(attr('data-emote')).toBe('')
  })

  it('μόνο τοπικά: καμία κλήση δικτύου, καμία αποθήκευση, καμία αλλαγή σε store', async () => {
    const fetchSpy = vi.fn()
    vi.stubGlobal('fetch', fetchSpy)
    const beacon = vi.fn()
    Object.defineProperty(navigator, 'sendBeacon', { value: beacon, configurable: true })
    const ls = vi.spyOn(Storage.prototype, 'setItem')
    const pinia = createPinia(); setActivePinia(pinia)
    useUiStore(); useMealsStore()
    const before = JSON.stringify(pinia.state.value)
    ls.mockClear()
    media([HOVER])
    w = mount(TapMascot, { props: { state: 'idle', rng: () => 0.01 }, attachTo: document.body, global: { plugins: [pinia] } })
    await nextTick()
    await press()                                   // peek + μπάλα
    vi.advanceTimersByTime(2100); await press('mouse', 50); await press('mouse', 50); await press('mouse', 50)   // ζάλη
    vi.advanceTimersByTime(2100)
    await el().trigger('pointerdown', { pointerType: 'touch' }); vi.advanceTimersByTime(600)                   // σσσ
    await el().trigger('pointerup', { pointerType: 'touch' })
    expect(fetchSpy).not.toHaveBeenCalled()
    expect(beacon).not.toHaveBeenCalled()
    expect(ls).not.toHaveBeenCalled()
    expect(JSON.stringify(pinia.state.value)).toBe(before)
    vi.unstubAllGlobals()
  })

  it('ακροατές μόνο πάνω στον Ταπ: στο window μόνο ένα παθητικό pointermove (μάτια), τίποτα στο document', async () => {
    media([HOVER])
    const win = vi.spyOn(window, 'addEventListener')
    const doc = vi.spyOn(document, 'addEventListener')
    tap(); await nextTick()
    expect(doc).not.toHaveBeenCalled()
    const calls = win.mock.calls.filter(([t]) => String(t).startsWith('pointer') || String(t).startsWith('touch') || t === 'click')
    expect(calls.map(([t, , o]) => [t, (o as AddEventListenerOptions)?.passive])).toEqual([['pointermove', true]])
  })
})
