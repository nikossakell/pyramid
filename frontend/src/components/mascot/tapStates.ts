/**
 * Ταπ: καταστάσεις και χρονισμοί (storyboard docs/design/tap/mockups/02_behaviours.png, docs/mascot.md).
 * Κάθε κατάσταση είναι ένα «καρέ βάσης» και (για τις one-shot) βήματα στον χρόνο· το τελικό καρέ είναι αυτό που μένει,
 * και αυτό δείχνεται αμέσως με «μειωμένη κίνηση» ή όταν το παιδί πατήσει πάνω στον Ταπ (skip).
 * Το σώμα δεν αλλάζει ποτέ μέγεθος ή σχήμα: κανένα καρέ δεν έχει πεδίο για το σώμα.
 */
import type { FaceId, PropId } from './tapArt'

export type TapState = 'idle' | 'save' | 'empty' | 'waiting' | 'offline' | 'newCard' | 'bye'
export const TAP_STATES: readonly TapState[] = ['idle', 'save', 'empty', 'waiting', 'offline', 'newCard', 'bye']
/** Κωδικός ομάδας τροφίμων του /food-groups (π.χ. 'vegetables'): ίδιος με το όνομα του εικονιδίου στο Icon.vue. */
export type FoodGroupId = string

export type Lid = 'closed' | 'ajar' | 'open'
export const LID_DEG: Record<Lid, number> = { closed: 0, ajar: -12, open: -38 }
/** Καμπύλη του καπακιού: ανοίγει ease-out, κλείνει με μικρή αναπήδηση, ή βιαστικά. */
export type LidEase = 'out' | 'bounce' | 'quick'
/** Θέση των εικονιδίων: κρυφά, πάνω από το ανοιχτό κουτί, μέσα (σβήνουν), ή πεσμένο δεξιά (αδέξιος). */
export type ChipPos = 'hidden' | 'rest' | 'in' | 'out'

export type Frame = {
  face: FaceId | 'look-right'     // look-right: το πρόσωπο idle με τα μάτια 6 px δεξιά
  lid: Lid
  lidMs: number
  lidEase: LidEase
  chips: ChipPos
  stray: ChipPos | null           // αδέξιος: το τελευταίο εικονίδιο κάνει άλλη διαδρομή
  bubble: boolean                 // «Μιαμ»
  prop: PropId | null             // zzz, wifi-off, card, hand
  propOut: boolean                // card: έξω από το κουτί
  wave: boolean                   // bye: ένα κούνημα του χεριού
}
export type Step = { at: number; frame: Partial<Frame> }
export type Timeline = { name: string; base: Frame; steps: Step[]; end: number }

export const MAX_CHIPS = 3
export const CHIP_STAGGER_MS = 120
export const CHIP_FALL_MS = 210          // 3 εικονίδια: 250 + 2×120 + 210 = 700 ms
export const MAX_ANIMATION_MS = 1500
export const LOOP_STATES: readonly TapState[] = ['empty', 'waiting']

const IDLE: Frame = { face: 'idle', lid: 'closed', lidMs: 250, lidEase: 'out', chips: 'hidden', stray: null, bubble: false,
  prop: null, propOut: false, wave: false }

/** Στατικές καταστάσεις και καταστάσεις με βρόχο: ένα καρέ (ο βρόχος είναι CSS, κλείνει με «μειωμένη κίνηση»). */
export const REST: Record<'idle' | 'empty' | 'waiting' | 'offline', Frame> = {
  idle: IDLE,
  empty: { ...IDLE, lid: 'ajar', face: 'sleepy', prop: 'zzz' },
  waiting: { ...IDLE, lid: 'ajar', face: 'look-down' },
  offline: { ...IDLE, prop: 'wifi-off' },
}

/** S11: πάντα 1,4 s, ίδιο για κάθε φαγητό. */
export const SAVE: Timeline = {
  name: 'save', base: IDLE, end: 1400, steps: [
    { at: 0, frame: { lid: 'open', lidMs: 250, lidEase: 'out', face: 'look-up', chips: 'rest' } },
    { at: 250, frame: { face: 'look-down', chips: 'in' } },
    { at: 700, frame: { lid: 'closed', lidMs: 400, lidEase: 'bounce', face: 'yum', bubble: true, chips: 'hidden' } },
    { at: 1100, frame: { face: 'blink' } },
    { at: 1220, frame: { face: 'yum' } },
  ],
}

/** Αδέξιος (~1/6, τυχαία): στη θέση του SAVE, 1,5 s. */
export const CLUMSY: Timeline = {
  name: 'clumsy', base: IDLE, end: 1500, steps: [
    { at: 0, frame: { lid: 'open', lidMs: 250, lidEase: 'out', face: 'look-up', chips: 'rest' } },
    { at: 250, frame: { face: 'look-down', chips: 'in', stray: 'out' } },
    { at: 500, frame: { face: 'look-right' } },
    { at: 700, frame: { face: 'awkward' } },
    { at: 950, frame: { lid: 'ajar', lidMs: 300, lidEase: 'out', face: 'look-down', stray: 'in' } },
    { at: 1250, frame: { lid: 'closed', lidMs: 150, lidEase: 'quick', face: 'awkward', chips: 'hidden', stray: 'hidden' } },
  ],
}

/** M03: το καπάκι ανοίγει και η κάρτα βγαίνει σε 600 ms. */
export const NEW_CARD: Timeline = {
  name: 'newCard', base: { ...IDLE, prop: 'card' }, end: 600, steps: [
    { at: 0, frame: { lid: 'open', lidMs: 250, lidEase: 'out', face: 'yum', propOut: true } },
  ],
}

/** S19: ένα κούνημα, μία φορά. */
export const BYE: Timeline = {
  name: 'bye', base: { ...IDLE, face: 'bye', prop: 'hand' }, end: 900, steps: [{ at: 0, frame: { wave: true } }],
}
export const WAVE_MS = 900

export function finalFrame(t: Timeline): Frame {
  return { ...t.steps.reduce<Frame>((f, s) => ({ ...f, ...s.frame }), { ...t.base }), wave: false }
}

export function timelineFor(state: TapState, clumsy: boolean): Timeline | null {
  if (state === 'save') return clumsy ? CLUMSY : SAVE
  if (state === 'newCard') return NEW_CARD
  if (state === 'bye') return BYE
  return null
}

export function restFrame(state: TapState): Frame {
  const t = timelineFor(state, false)
  return t ? finalFrame(t) : REST[state as keyof typeof REST]
}

/** Τα εικονίδια του γεύματος: διακριτές ομάδες, έως 3, στη σειρά που δίνεται (η σειρά του καταλόγου, από το
 *  meals.shownGroups). Ποτέ ταξινόμηση ή μέτρημα με ποσότητα ή μερίδα: η συνάρτηση δεν τα ξέρει καν. */
export function tapChips(groups: readonly FoodGroupId[]): FoodGroupId[] {
  return [...new Set(groups)].slice(0, MAX_CHIPS)
}

// ---- Emotes: μόνο τοπικά (καμία κλήση, κανένα audit, καμία αποθήκευση, καμία ανταμοιβή)
export type EmoteKind = 'peek' | 'dizzy' | 'shh'
export const EMOTE_MS: Record<EmoteKind, number> = { peek: 600, dizzy: 900, shh: 900 }
export const EMOTE_FRAME: Record<EmoteKind, Partial<Frame>> = {
  peek: { lid: 'ajar', lidMs: 180, lidEase: 'out', face: 'look-up' },
  dizzy: { face: 'dizzy' },
  shh: { face: 'shh' },
}
export const EMOTE_COOLDOWN_MS = 2000
export const TRIPLE_TAP_WINDOW_MS = 600
export const LONG_PRESS_MS = 500
export const LONG_PRESS_SLOP_PX = 10
export const EYE_FOLLOW_MAX = 6
export const BLINK_MS = 120

/** Βοηθός: μηνύματα ασφαλείας / υποστήριξης δείχνονται ΧΩΡΙΣ τον Ταπ (ούτε εικόνα ούτε όνομα, κανένα animation). */
export const NO_TAP_KINDS: readonly string[] = ['support', 'sensitive', 'refer_support', 'health', 'health_urgent']
export function showsTap(kind: string): boolean {
  return !NO_TAP_KINDS.includes(kind)
}
