// @vitest-environment jsdom
// Ταπ (TapMascot, docs/mascot.md): κανόνες 1–5 και χρονισμοί του storyboard.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { mount, type VueWrapper } from '@vue/test-utils'
import { nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import TapMascot from '@/components/mascot/TapMascot.vue'
import { TAP_CLUMSY_P, blinkDelay, seededRng, shouldBeClumsy } from '@/components/mascot/tapRandom'
import {
  BYE, CLUMSY, EMOTE_MS, MAX_ANIMATION_MS, NEW_CARD, SAVE, TAP_STATES, finalFrame, tapChips, type TapState,
} from '@/components/mascot/tapStates'

const src = (p: string) => readFileSync(resolve(process.cwd(), 'src', p), 'utf-8')

/** matchMedia με ακροατές: ο Ταπ ακούει το change του prefers-reduced-motion. */
function media(initial: Record<string, boolean> = {}) {
  const state = { ...initial }
  const listeners: Record<string, ((e: { matches: boolean }) => void)[]> = {}
  window.matchMedia = (query: string) => ({
    get matches() { return !!state[query] }, media: query, onchange: null,
    addEventListener: (_: string, f: (e: { matches: boolean }) => void) => { (listeners[query] ??= []).push(f) },
    removeEventListener: (_: string, f: (e: { matches: boolean }) => void) => { listeners[query] = (listeners[query] ?? []).filter((g) => g !== f) },
    addListener() {}, removeListener() {}, dispatchEvent: () => false,
  }) as unknown as MediaQueryList
  return {
    set(query: string, matches: boolean) { state[query] = matches; for (const f of listeners[query] ?? []) f({ matches }) },
  }
}
const REDUCE = '(prefers-reduced-motion: reduce)'
const NOT_CLUMSY = () => 0.9
const CLUMSY_RNG = () => 0.05

let w: VueWrapper | null = null
const tap = (props: Record<string, unknown>) => (w = mount(TapMascot, { props, attachTo: document.body }))
const at = (wr: VueWrapper) => wr.get('[data-tap]').attributes()
beforeEach(() => { vi.useFakeTimers(); media() })
afterEach(() => { w?.unmount(); w = null; vi.useRealTimers() })

describe('κανόνας 3: η αδεξιότητα είναι μόνο τυχαία', () => {
  it('shouldBeClumsy παίρνει ΜΟΝΟ την πηγή τυχαιότητας', () => {
    expect(shouldBeClumsy.length).toBe(1)
    expect(shouldBeClumsy.toString()).toMatch(/^function shouldBeClumsy\(rng\)/)
    expect(TAP_CLUMSY_P).toBe(1 / 6)
  })
  it('με σταθερό seed η συχνότητα είναι ~1/6', () => {
    const rng = seededRng(2026)
    let n = 0
    for (let i = 0; i < 60_000; i++) if (shouldBeClumsy(rng)) n++
    expect(n / 60_000).toBeGreaterThan(0.16)
    expect(n / 60_000).toBeLessThan(0.173)
    // ίδιο seed → ίδια ακολουθία
    const a = seededRng(7), b = seededRng(7)
    expect(Array.from({ length: 20 }, () => shouldBeClumsy(a))).toEqual(Array.from({ length: 20 }, () => shouldBeClumsy(b)))
  })
  it('ο Ταπ αποφασίζει μόνος του, από το rng: τα ίδια φαγητά με άλλο rng → άλλη εκδοχή', async () => {
    const groups = ['vegetables', 'fruit']
    tap({ state: 'save', groups, rng: NOT_CLUMSY })
    await nextTick()
    expect(at(w!)['data-anim']).toBe('save')
    w!.unmount()
    tap({ state: 'save', groups, rng: CLUMSY_RNG })
    await nextTick()
    expect(at(w!)['data-anim']).toBe('clumsy')
  })
  it('βλεφάρισμα κάθε 4–7 s', () => {
    expect(blinkDelay(() => 0)).toBe(4000)
    expect(blinkDelay(() => 0.9999)).toBe(7000)
  })
})

describe('κανόνας 2: ίδια αντίδραση για κάθε φαγητό', () => {
  it('εικονίδια: διακριτές ομάδες, έως 3, στη σειρά του καταλόγου που δίνεται (ποτέ με ποσότητα)', () => {
    expect(tapChips(['vegetables', 'fruit', 'vegetables', 'dairy', 'fish'])).toEqual(['vegetables', 'fruit', 'dairy'])
    expect(tapChips([])).toEqual([])
    expect(tapChips.length).toBe(1)
  })

  async function trace(groups: string[]): Promise<string[]> {
    const wr = tap({ state: 'save', groups, rng: NOT_CLUMSY })
    await nextTick()
    const out: string[] = []
    for (let t = 0; t <= 1500; t += 50) {
      await nextTick()
      out.push(`${at(wr)['data-face']}/${at(wr)['data-lid']}/${wr.find('.tap-bubble').attributes('style')}`)
      vi.advanceTimersByTime(50)
    }
    wr.unmount()
    return out
  }
  it('η αποθήκευση και το «μιαμ» είναι ίδια, ό,τι κι αν καταγράφηκε', async () => {
    const a = await trace(['vegetables'])
    const b = await trace(['sweets_snacks', 'sugary_drinks', 'processed_meat'])
    const c = await trace([])
    expect(b).toEqual(a)
    expect(c).toEqual(a)
  })
  it('τα εικονίδια είναι τα υπάρχοντα εικονίδια κατηγοριών, στο χρώμα της ομάδας', () => {
    const wr = tap({ state: 'save', groups: ['fruit', 'legumes'], rng: NOT_CLUMSY })
    const chips = wr.findAll('.tap-chip')
    expect(chips.map((c) => c.attributes('data-group'))).toEqual(['fruit', 'legumes'])
    expect(chips[0].find('path').attributes('d')).toBe(src('components/ui/iconPaths.ts').match(/fruit: '([^']+)'/)![1])
    expect(src('components/mascot/TapMascot.vue')).toMatch(/\.tap-chip-fill \{ fill: var\(--tap-chip\)/)
    expect(src('styles/tokens.css')).toMatch(/--tap-chip: var\(--color-positive\)/)
  })
})

describe('κανόνας 1: το σώμα δεν αλλάζει ποτέ μέγεθος ή σχήμα', () => {
  const BODY = { x: '32', y: '84', width: '136', height: '92', rx: '24' }
  const body = (wr: VueWrapper) => {
    const a = wr.get('.tap-body .tap-body-fill').attributes()
    return { x: a.x, y: a.y, width: a.width, height: a.height, rx: a.rx }
  }
  it.each(TAP_STATES)('κατάσταση %s, σε όλη τη διάρκεια', async (state) => {
    const wr = tap({ state, groups: ['vegetables', 'fruit', 'dairy'], rng: CLUMSY_RNG })
    for (let t = 0; t <= 1600; t += 100) {
      await nextTick()
      expect(body(wr)).toEqual(BODY)
      expect(wr.get('.tap-body').attributes('transform')).toBeUndefined()
      vi.advanceTimersByTime(100)
    }
  })
  it('κανένα keyframe ή transition δεν αλλάζει μέγεθος (scale) και δεν αγγίζει το .tap-body', () => {
    const css = src('components/mascot/TapMascot.vue').split('<style>')[1]
    for (const k of css.match(/@keyframes[^{]+\{(?:[^{}]*\{[^}]*\})*[^}]*\}/g) ?? []) expect(k).not.toMatch(/scale/)
    expect(css).not.toMatch(/\.tap-body[\s,{]/)
  })
})

describe('χρονισμοί (storyboard)', () => {
  it('κάθε one-shot ≤ 1,5 s· κάθε emote ≤ 1,5 s', () => {
    for (const t of [SAVE, CLUMSY, NEW_CARD, BYE]) {
      expect(t.end).toBeLessThanOrEqual(MAX_ANIMATION_MS)
      for (const s of t.steps) expect(s.at).toBeLessThan(t.end)
    }
    expect(SAVE.end).toBe(1400)
    expect(CLUMSY.end).toBe(1500)
    expect(NEW_CARD.end).toBe(600)
    for (const ms of Object.values(EMOTE_MS)) expect(ms).toBeLessThanOrEqual(MAX_ANIMATION_MS)
  })

  it('save: καπάκι ανοίγει (0–250), εικονίδια μέσα (250–700), κλείνει + μιαμ (700–1100), βλεφάρισμα, done στα 1400', async () => {
    const done = vi.fn()
    const wr = mount(TapMascot, { props: { state: 'save', groups: ['vegetables', 'fruit'], rng: NOT_CLUMSY, onDone: done } })
    w = wr
    await nextTick()
    vi.advanceTimersByTime(1); await nextTick()
    expect(at(wr)).toMatchObject({ 'data-lid': 'open', 'data-face': 'look-up' })
    expect(wr.find('.tap-lid').attributes('style')).toContain('rotate(-38deg)')
    vi.advanceTimersByTime(300); await nextTick()
    expect(at(wr)['data-face']).toBe('look-down')
    expect(wr.find('.tap-chip').attributes('style')).toContain('translate(98px, 100px)')
    vi.advanceTimersByTime(450); await nextTick()                 // 751
    expect(at(wr)).toMatchObject({ 'data-lid': 'closed', 'data-face': 'yum' })
    expect(wr.find('.tap-bubble').attributes('style')).toContain('opacity: 1')
    expect(wr.find('.tap-bubble text').text()).toBe('Μιαμ')
    vi.advanceTimersByTime(400); await nextTick()                 // 1151
    expect(at(wr)['data-face']).toBe('blink')
    expect(done).not.toHaveBeenCalled()
    vi.advanceTimersByTime(250); await nextTick()                 // 1401
    expect(done).toHaveBeenCalledTimes(1)
    expect(at(wr)).toMatchObject({ 'data-lid': 'closed', 'data-face': 'yum' })
  })

  it('αδέξιος: ένα εικονίδιο πετάγεται δεξιά, κοιτάζει, αμήχανος, το μαζεύει, κλείνει βιαστικά (1500)', async () => {
    const done = vi.fn()
    const wr = mount(TapMascot, { props: { state: 'save', groups: ['vegetables', 'fruit'], rng: CLUMSY_RNG, onDone: done } })
    w = wr
    await nextTick()
    vi.advanceTimersByTime(300); await nextTick()
    expect(wr.findAll('.tap-chip')[1].attributes('style')).toContain('translate(178px, 160px)')
    vi.advanceTimersByTime(250); await nextTick()                 // 550
    expect(wr.get('.tap-face').attributes('transform')).toBe('translate(6 0)')
    vi.advanceTimersByTime(200); await nextTick()                 // 750
    expect(at(wr)['data-face']).toBe('awkward')
    vi.advanceTimersByTime(250); await nextTick()                 // 1000
    expect(at(wr)).toMatchObject({ 'data-lid': 'ajar', 'data-face': 'look-down' })
    vi.advanceTimersByTime(300); await nextTick()                 // 1300
    expect(at(wr)).toMatchObject({ 'data-lid': 'closed', 'data-face': 'awkward' })
    vi.advanceTimersByTime(200); await nextTick()                 // 1500
    expect(done).toHaveBeenCalledTimes(1)
  })

  it('empty / waiting / offline / newCard / bye: τα καρέ του storyboard', async () => {
    const expectations: [TapState, Record<string, string>, string | null][] = [
      ['empty', { 'data-lid': 'ajar', 'data-face': 'sleepy' }, 'tap--breathe'],
      ['waiting', { 'data-lid': 'ajar', 'data-face': 'look-down' }, 'tap--rummage'],
      ['offline', { 'data-lid': 'closed', 'data-face': 'idle' }, null],
    ]
    for (const [state, attrs, loop] of expectations) {
      const wr = tap({ state })
      await nextTick()
      expect(at(wr)).toMatchObject(attrs)
      if (loop) expect(wr.get('[data-tap]').classes()).toContain(loop)
      wr.unmount()
    }
    expect(tap({ state: 'empty' }).find('.tap-prop svg').html()).toContain('#C9D2F0')     // zzz
    w!.unmount()
    expect(tap({ state: 'offline' }).find('.tap-prop').attributes('transform')).toBe('rotate(180 100 28)')
    w!.unmount()
    const card = tap({ state: 'newCard' })
    await nextTick(); vi.advanceTimersByTime(1); await nextTick()
    expect(card.find('.tap-card').classes()).toContain('tap-card--out')
    expect(at(card)).toMatchObject({ 'data-lid': 'open', 'data-face': 'yum' })
    card.unmount()
    const bye = tap({ state: 'bye' })
    await nextTick(); vi.advanceTimersByTime(1); await nextTick()
    expect(bye.find('.tap-hand').classes()).toContain('tap-hand--wave')
    vi.advanceTimersByTime(900); await nextTick()
    expect(bye.find('.tap-hand').classes()).not.toContain('tap-hand--wave')            // μία φορά
  })

  it('idle: βλεφάρισμα 120 ms', async () => {
    const wr = tap({ state: 'idle', rng: () => 0 })
    await nextTick()
    vi.advanceTimersByTime(4000); await nextTick()
    expect(at(wr)['data-face']).toBe('blink')
    vi.advanceTimersByTime(120); await nextTick()
    expect(at(wr)['data-face']).toBe('idle')
  })
})

describe('κανόνας 5: μειωμένη κίνηση, skip, προσβασιμότητα, χωρίς ήχο', () => {
  it('skip: ένα πάτημα πάνω στον Ταπ τελειώνει το animation στο τελικό καρέ', async () => {
    const done = vi.fn()
    const wr = mount(TapMascot, { props: { state: 'save', groups: ['fruit'], rng: NOT_CLUMSY, onDone: done } })
    w = wr
    await nextTick(); vi.advanceTimersByTime(300); await nextTick()
    await wr.get('[data-tap]').trigger('pointerdown', { pointerType: 'touch', clientX: 1, clientY: 1 })
    expect(done).toHaveBeenCalledTimes(1)
    expect(at(wr)).toMatchObject({ 'data-lid': 'closed', 'data-face': 'yum' })
    vi.advanceTimersByTime(2000); await nextTick()
    expect(done).toHaveBeenCalledTimes(1)
  })

  it('prefers-reduced-motion: τελικό καρέ αμέσως, done, κανένας βρόχος', async () => {
    media({ [REDUCE]: true })
    const done = vi.fn()
    const wr = mount(TapMascot, { props: { state: 'save', groups: ['fruit'], rng: NOT_CLUMSY, onDone: done } })
    w = wr
    await nextTick()
    expect(done).toHaveBeenCalledTimes(1)
    expect(at(wr)).toMatchObject({ 'data-lid': 'closed', 'data-face': 'yum' })
    expect(wr.find('.tap-bubble').attributes('style')).toContain('opacity: 1')
    expect(wr.get('[data-tap]').classes()).toContain('tap--reduced')
    wr.unmount()
    const empty = tap({ state: 'empty' })
    await nextTick()
    expect(empty.get('[data-tap]').classes()).not.toContain('tap--breathe')
    expect(at(empty)).toMatchObject({ 'data-lid': 'ajar', 'data-face': 'sleepy' })
    vi.advanceTimersByTime(10_000); await nextTick()
    expect(at(empty)['data-face']).toBe('sleepy')
  })

  it('ακούει το change: ο βρόχος σταματά και το animation που τρέχει πάει στο τέλος', async () => {
    const m = media()
    const empty = tap({ state: 'empty' })
    await nextTick()
    expect(empty.get('[data-tap]').classes()).toContain('tap--breathe')
    m.set(REDUCE, true); await nextTick()
    expect(empty.get('[data-tap]').classes()).not.toContain('tap--breathe')
    empty.unmount()
    m.set(REDUCE, false)
    const done = vi.fn()
    const wr = mount(TapMascot, { props: { state: 'save', rng: NOT_CLUMSY, onDone: done } })
    w = wr
    await nextTick(); vi.advanceTimersByTime(100)
    m.set(REDUCE, true); await nextTick()
    expect(done).toHaveBeenCalledTimes(1)
    expect(at(wr)['data-face']).toBe('yum')
  })

  it('το SVG είναι aria-hidden· κανένας ήχος, καμία λήψη αρχείου, καμία βιβλιοθήκη animation', () => {
    for (const variant of ['full', 'mark']) {
      const wr = tap({ state: 'idle', variant })
      expect(wr.get('svg').attributes('aria-hidden')).toBe('true')
      expect(wr.get('[data-tap]').attributes('role')).toBeUndefined()
      wr.unmount()
    }
    const code = ['TapMascot.vue', 'tapStates.ts', 'tapRandom.ts', 'tapArt.ts'].map((f) => src(`components/mascot/${f}`)).join('\n')
    expect(code).not.toMatch(/Audio|notifySound|fetch\(|import\(|lottie|rive|gsap|framer|\.svg['"]/i)
    const pkg = JSON.parse(readFileSync(resolve(process.cwd(), 'package.json'), 'utf-8'))
    expect(Object.keys(pkg.dependencies).sort()).toEqual(['onnxruntime-web', 'pinia', 'vue', 'vue-router'])
  })

  it('το τελικό καρέ κάθε one-shot', () => {
    expect(finalFrame(SAVE)).toMatchObject({ face: 'yum', lid: 'closed', bubble: true, chips: 'hidden' })
    expect(finalFrame(CLUMSY)).toMatchObject({ face: 'awkward', lid: 'closed', chips: 'hidden', stray: 'hidden' })
    expect(finalFrame(NEW_CARD)).toMatchObject({ face: 'yum', lid: 'open', propOut: true })
    expect(finalFrame(BYE)).toMatchObject({ face: 'bye', wave: false })
  })

  it('σήμα (mark) για 24–48 px: χωρίς δείκτη, χωρίς emotes· waiting ψάχνει με το καπάκι', () => {
    const wr = tap({ state: 'waiting', variant: 'mark', size: 44 })
    expect(wr.get('[data-tap]').attributes('style')).toContain('width: 44px')
    expect(wr.get('svg').attributes('viewBox')).toBe('0 0 48 48')
    expect(wr.get('[data-tap]').classes()).toEqual(expect.arrayContaining(['tap--mark', 'tap--rummage']))
  })
})
