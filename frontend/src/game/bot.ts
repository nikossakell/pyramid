// Αυτόματος παίκτης για tests και ρύθμιση δυσκολίας. ΔΕΝ εισάγεται από την εφαρμογή (test: δεν υπάρχει στο bundle).
// Port του docs/game/reference/demo_bot.js: «σκέφτεται» κάθε d·(0,6–1,4) s, μαζεύει παγάκια, μία ενέργεια ανά σκέψη.
// Γενικευμένο ανά ρόλο κάρτας (το demo ήξερε μόνο τις 7 κάρτες του), με seeded RNG αντί για Math.random.
import { CARDS } from './cards'
import {
  canPlace, COLS, createBattle, DT, place, step, tapIce, tapMove, tapReady, unitAt, X0, CW, grab,
  type Battle,
} from './engine'
import { deckSize, PER_WORLD } from './levels'
import { mulberry32, type Rng } from './rng'
import type { CardDef, LevelDef } from './types'

export interface BotProfile { d: number; grab: number; multi: boolean; idle: number; tap: boolean }

export const BOTS: Record<'good' | 'medium' | 'novice', BotProfile> = {
  good: { d: 0.8, grab: 1, multi: true, idle: 0.05, tap: true },
  medium: { d: 1.6, grab: 0.85, multi: false, idle: 0.2, tap: true },
  novice: { d: 2.8, grab: 0.8, multi: false, idle: 0.25, tap: false },
}

export interface BotResult { win: boolean; lids: number; clock: number; why: string }

const MULTI_ROW = new Set(['octopus', 'mandarin'])
const RADIUS_BURST = new Set(['pomegranate'])
const ROW_BURST = new Set(['watermelon', 'sardines', 'salmon'])
const ONE_USE_CONTROL = new Set(['broccoli', 'peas', 'banana'])
const LASTING_CONTROL = new Set(['onion', 'pasta'])

/** Μία σκέψη του bot: ίδια σειρά προτεραιοτήτων με το demo. */
function think(B: Battle, o: BotProfile, rng: Rng): void {
  const has = (pred: (c: CardDef) => boolean): CardDef[] => B.deck.filter(pred)
  const ready = (c: CardDef): boolean => canPlace(B, c.id)

  const fresh = B.cubes.find((c) => c.t > 0.6 && !c.got)
  if (fresh && rng() < o.grab) {
    grab(B, fresh)
    if (o.multi) for (const c of B.cubes) if (!c.got && rng() < o.grab) grab(B, c)
  }
  const frozen = B.units.find((u) => u.frozen > 0)
  if (frozen && rng() < o.grab) for (let i = 0; i < (o.multi ? 3 : 1); i++) tapIce(B, frozen)
  if (rng() < o.idle) return

  const guard = (r: number): number => B.units.reduce((a, u) => {
    if (u.card.role !== 'shoot') return a
    const reach = MULTI_ROW.has(u.card.id) ? Math.abs(u.r - r) <= 1 : u.r === r
    return reach ? a + 1 : a
  }, 0)
  const danger = B.lanes.map((r) => {
    const es = B.foes.filter((e) => e.r === r && e.hp > 0)
    return { r, g: guard(r), near: es.length ? Math.min(...es.map((e) => e.x)) : 999, hp: es.reduce((a, e) => a + e.hp, 0), n: es.length }
  })

  if (o.tap && tapReady(B)) {
    const e = B.foes.filter((f) => f.hp > 0 && f.x < (f.boss ? 380 : 150)).sort((a, b) => Number(b.boss) - Number(a.boss) || a.x - b.x)[0]
    if (e) { tapMove(B, e); return }
  }
  const put = (c: CardDef, cols: number[], r: number): boolean => {
    for (const col of cols) if (col >= 0 && col < COLS && !unitAt(B, col, r) && place(B, c.id, col, r)) return true
    return false
  }
  const score = (d: typeof danger[number]): number => d.hp * 2 - d.g * 7 + (d.n ? (450 - d.near) / 20 : 0)
  const hot = danger.slice().sort((a, b) => score(b) - score(a))
  const colOf = (x: number): number => Math.max(0, Math.min(COLS - 1, Math.floor((x - X0) / CW)))

  for (const c of has((x) => RADIUS_BURST.has(x.id) && ready(x))) {
    const big = B.foes.filter((e) => e.x < 330 && e.hp > 0).map((e) => ({ e, n: B.foes.filter((q) => Math.abs(q.r - e.r) <= 1 && Math.abs(q.x - e.x) < 90).length + (e.boss ? 3 : 0) })).sort((a, b) => b.n - a.n)[0]
    if (big && big.n >= 2) { const cc = colOf(big.e.x); if (put(c, [cc, cc - 1, cc + 1], big.e.r)) return }
  }
  for (const c of has((x) => ROW_BURST.has(x.id) && ready(x))) {
    const d = hot[0]
    if (d && d.hp >= 12 && put(c, [1, 2, 0], d.r)) return
  }
  for (const c of has((x) => ONE_USE_CONTROL.has(x.id) && ready(x))) {
    const d = danger.filter((x) => x.n && x.near < 220).sort((a, b) => a.near - b.near)[0]
    if (d && (d.n >= 2 || d.near < 150)) {
      const cc = c.id === 'banana' ? Math.max(0, colOf(d.near) - 1) : 1
      if (put(c, [cc, cc - 1, 0, 2], d.r)) return
    }
  }
  const walls = has((x) => x.role === 'wall' && ready(x))
  if (walls.length) {
    const d = danger.filter((x) => x.near < 330 && x.near > 120 && !B.units.some((u) => u.r === x.r && u.card.role === 'wall')).sort((a, b) => a.near - b.near)[0]
    if (d) { const cc = Math.max(1, Math.min(4, colOf(d.near) - 1)); if (put(walls[walls.length - 1], [cc, cc - 1].filter((x) => x > 0), d.r)) return }
  }
  const need = hot[0]
  const ny = B.units.filter((u) => u.card.role === 'ice').length
  const urgent = danger.some((d) => d.n && d.g === 0)
  const ice = has((x) => x.role === 'ice')[0]
  if (ice && !urgent && ny < (B.level.level > 1 ? 3 : 2) && B.clock < B.dur * 0.5) {
    const r = B.lanes.find((x) => !unitAt(B, 0, x))
    if (r !== undefined && ready(ice) && put(ice, [0], r)) return
    if (B.ice < 2) return
  }
  for (const c of has((x) => MULTI_ROW.has(x.id) && ready(x))) {
    if (B.ice >= c.cost && B.units.filter((u) => MULTI_ROW.has(u.card.id)).length < 3) {
      const mid = B.lanes.filter((r) => r === 1 || r === 2)
      if (put(c, [1, 2, 0], mid[Math.floor(rng() * mid.length)] ?? B.lanes[0])) return
    }
  }
  if (need) for (const c of has((x) => LASTING_CONTROL.has(x.id) && ready(x))) {
    if (need.g >= 2 && need.n && !B.units.some((u) => u.r === need.r && u.card.id === c.id) && put(c, [2, 3], need.r)) return
  }
  for (const c of has((x) => x.role === 'support' && ready(x))) {
    if (B.ice < c.cost + 4 || B.units.filter((u) => u.card.role === 'support').length >= 2) continue
    if (c.id === 'lentil-soup' && !(B.rules.has('cold') || B.rules.has('blizzard'))) continue
    const s = B.units.find((u) => u.card.role === 'shoot' && (!unitAt(B, u.c + 1, u.r) || (u.c > 0 && !unitAt(B, u.c - 1, u.r))))
    if (s && put(c, [s.c + 1, s.c - 1], s.r)) return
  }
  if (need) {
    const shooters = has((x) => x.role === 'shoot' && !MULTI_ROW.has(x.id) && ready(x)).sort((a, b) => newness(b) - newness(a))
    for (const c of shooters) if (put(c, [1, 2, 0, 3], need.r)) return
  }
}

/** Παίζει μία μάχη με seeded RNG για τη μηχανή και για το bot. */
export function playBattle(level: LevelDef, deck: CardDef[], seed: number, o: BotProfile = BOTS.medium, maxT = 400): BotResult {
  const B = createBattle({ level, deck, rng: mulberry32(seed) })
  const rng = mulberry32(seed ^ 0x5bd1e995)
  let next = 0
  while (B.state === 'play' && B.t < maxT) {
    step(B, DT)
    B.events.length = 0
    if (B.t < next) continue
    next = B.t + o.d * (0.6 + rng() * 0.8)
    think(B, o, rng)
  }
  return { win: B.state === 'win', lids: B.lids, clock: B.clock, why: B.why }
}

export function winRate(level: LevelDef, deck: CardDef[], n: number, o: BotProfile = BOTS.medium, seed0 = 1): number {
  let w = 0
  for (let i = 0; i < n; i++) w += playBattle(level, deck, seed0 + i * 7919, o).win ? 1 : 0
  return w / n
}

/** Στόχοι νικών του μέτριου bot: [κάτω, πάνω]. Κάθε κόσμος ξεκινά πιο ήρεμα από εκεί που τελείωσε ο προηγούμενος (μαθαίνει
 *  κάτι νέο) και σφίγγει ως την 28η. Αφεντικά στη 12η και στην 28η. */
export function band(n: number): [number, number] {
  const p = ((n - 1) % PER_WORLD) + 1
  const world = Math.floor((n - 1) / PER_WORLD)
  const row = BANDS[world]
  return p <= 4 ? row[0] : p <= 11 ? row[1] : p === 12 ? row[2] : p <= 24 ? row[3] : row[4]
}
const BANDS: readonly (readonly [number, number][])[] = [
  [[0.95, 1], [0.8, 0.92], [0.62, 0.77], [0.66, 0.82], [0.58, 0.74]],
  [[0.76, 0.9], [0.7, 0.85], [0.58, 0.74], [0.58, 0.75], [0.52, 0.7]],
  [[0.7, 0.85], [0.64, 0.8], [0.54, 0.7], [0.5, 0.68], [0.45, 0.64]],
]

/** Η μέτρηση του tuner και του γρήγορου test: τράπουλα του «αναμενόμενου παιδιού», σταθερά seeds. */
export function measureLevel(L: LevelDef, n: number, o: BotProfile = BOTS.medium): number {
  return winRate(L, botDeck(ownedAt(L.level), deckSize(L)), n, o, 1000 + L.level)
}

// ---------- πρότυπο παιδιού: πόσες κάρτες έχει, ανά πίστα ----------
// Προφίλ «typical» του docs/game/tuning/packs.json (scripts/simulate_packs.py, το ελέγχει test). Η πίστα n ανοίγει με n − 2
// ημέρες καταγραφής, άρα αυτές είναι οι κάρτες του παιδιού την ημέρα που την πρωτοβλέπει.

export const TYPICAL: readonly { days: number; owned: number }[] = [
  { days: 0, owned: 3 }, { days: 1, owned: 4 }, { days: 7, owned: 6 }, { days: 14, owned: 8.5 }, { days: 28, owned: 13.5 },
  { days: 42, owned: 18.5 }, { days: 56, owned: 23.3 }, { days: 84, owned: 27 },
]

function expectedCards(n: number): number {
  const d = Math.max(0, n - 2)
  for (let i = 1; i < TYPICAL.length; i++) {
    const a = TYPICAL[i - 1], b = TYPICAL[i]
    if (d <= b.days) return a.owned + (b.owned - a.owned) * (d - a.days) / (b.days - a.days)
  }
  return TYPICAL[TYPICAL.length - 1].owned
}

/** Οι κάρτες που έχει το παιδί όταν παίζει την πίστα n: οι πρώτες με τη σταθερή σειρά. */
export const ownedAt = (n: number): CardDef[] => CARDS.slice(0, Math.round(expectedCards(n)))
const newness = (c: CardDef): number => CARDS.indexOf(c)

/** Η τράπουλα του bot: Γιαούρτι, οι νεότερες βολές, ένας τοίχος, μετά ό,τι νεότερο. Σταθερή, για συγκρίσιμες μετρήσεις. */
export function botDeck(owned: CardDef[], size: number, force?: string): CardDef[] {
  const byNew = owned.slice().sort((a, b) => newness(b) - newness(a))
  const out: CardDef[] = []
  const add = (c: CardDef | undefined): void => { if (c && !out.includes(c) && out.length < size) out.push(c) }
  add(owned.find((c) => c.role === 'ice'))
  if (force) add(owned.find((c) => c.id === force))
  add(byNew.find((c) => c.role === 'shoot'))
  add(byNew.find((c) => c.role === 'wall'))
  add(byNew.filter((c) => c.role === 'shoot')[1])
  add(byNew.find((c) => c.role === 'burst'))
  add(byNew.find((c) => c.role === 'control'))
  for (const c of byNew) add(c)
  return out
}
