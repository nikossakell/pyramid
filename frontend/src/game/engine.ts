// Fridge Fight: κανόνες μάχης. Καθαρή TypeScript: χωρίς Vue, DOM, Date ή Math.random. Το RNG δίνεται απ' έξω (seed),
// το βήμα είναι σταθερό (DT = 1/60 s), οπότε ίδιο seed + ίδιες κινήσεις = ίδια μάχη. Η απόδοση (canvas) και ο ήχος
// μόνο ακούν τα γεγονότα (`events`).
//
// Port του docs/game/reference/demo_engine.js (κάρτες και εχθροί του demo, ίδιοι κανόνες) με 1 παγάκι = 1 (το demo
// μετρούσε ανά 25), και επέκταση στις 27 κάρτες, 18 εχθρούς, κανόνες κόσμων και παραλλαγές (docs/game/PLAN.md).
import { BATTLE, num } from './cards'
import { FOES, foe as foeDef, foeOf } from './foes'
import { activeRules, deckSize } from './levels'
import { pick, type Rng } from './rng'
import type {
  BattleState, CardDef, Cube, Foe, FoeDef, GameEvent, LevelDef, ModifierId, RuleId, Shot, Unit, Zone, ZoneKind,
} from './types'

// ---------- ταμπλό (λογικές μονάδες) ----------
export const W = 390
export const H = 456
export const X0 = 62
export const CW = 62
export const TOP = 44
export const RH = 100
export const COLS = 5
export const SPAWN_X = 408
export const BREACH_X = 44
export const TAP_X = 31
export const DT = 1 / 60
export const cx = (c: number): number => X0 + c * CW + CW / 2
export const floorY = (r: number): number => TOP + (r + 1) * RH
export const colAt = (x: number): number => Math.floor((x - X0) / CW)
export const lanesFor = (shelves: number): number[] => (shelves >= 4 ? [0, 1, 2, 3] : shelves === 3 ? [1, 2, 3] : [1, 2])

const SHOT_SPEED = 210
const CUBE_FALL = 95
const DOOR_OPEN_S = 3
const DOOR_WARN_S = 1
const COLD_EVERY_S = 14
const BLIZZARD_EVERY_S = 30
const FREEZE_TAPS = 3
const LOW_ICE_START = 4
const LOW_ICE_EVERY_S = 8
const HALF_ICE_EVERY_S = 9
const FAST_FOES = 1.25
const MINI_BOSS_HP = 0.4
const MINI_BOSS_AT = 0.8
const BOSS_SPEW_S = 8
/** Φως γύρω από κάθε φαγητό στις σκοτεινές πίστες (λογικά px)· το ίδιο ζωγραφίζει ο renderer. */
export const LIGHT_R = 70
const MOTH_REACH = CW * 1.5          // ο Σκόρος σβήνει το φως των φαγητών του ραφιού του ως μία θέση μακριά
const ROACH_RUN = 1.8                // η Κατσαρίδα στο σκοτάδι, έξω από το φως
const HELP_LIDS = 1
const HELP_ICE = 4

export interface BattleOptions {
  level: LevelDef
  deck: CardDef[]
  rng: Rng
  /** Βοήθεια του Ταπ μετά από 3 ήττες: +1 καπάκι, +4 παγάκια μάχης. */
  helped?: boolean
}

export interface Battle {
  level: LevelDef
  rules: Set<RuleId>
  modifier: ModifierId | null
  lanes: number[]
  deck: CardDef[]
  rng: Rng
  t: number
  clock: number
  dur: number
  held: boolean
  ice: number
  lids: number
  maxLids: number
  tapCd: number
  tapEnabled: boolean
  dropTimer: number
  dropEvery: number
  queue: { t: number; foe: FoeDef; hpMul: number }[]
  qi: number
  units: Unit[]
  foes: Foe[]
  shots: Shot[]
  cubes: Cube[]
  zones: Zone[]
  cds: Record<string, number>
  lastRow: number
  firstToShooter: number
  speed: number
  doorEvery: number
  doorNext: number
  doorOpenUntil: number
  doorWarned: boolean
  coldNext: number
  blizzardNext: number
  dark: boolean
  state: BattleState
  why: string
  events: GameEvent[]
  nextId: number
  ruleShown: Set<string>
  /** Υπάρχει Σπανάκι / Φακές σούπα στο ράφι (υπολογίζεται μία φορά ανά βήμα, για ταχύτητα). */
  spinach: boolean
  soup: boolean
}

// ---------- δημιουργία ----------

export function createBattle(o: BattleOptions): Battle {
  const l = o.level
  const rules = new Set(activeRules(l))
  const lowIce = rules.has('low-ice')
  const dropEvery = lowIce ? LOW_ICE_EVERY_S
    : l.modifier === 'half-ice' ? HALF_ICE_EVERY_S
      : l.level <= 3 ? BATTLE.falling_ice_every_s_levels_1_3 : BATTLE.falling_ice_every_s
  const bossMul = l.boss_hp_multiplier ?? 1
  const queue = l.waves.map(([t, id]) => {
    const f = foeDef(id)
    return { t, foe: f, hpMul: l.foe_hp_multiplier * (f.role === 'boss' ? bossMul : 1) }
  })
  if (l.modifier === 'mini-boss') {
    queue.push({ t: l.duration_s * MINI_BOSS_AT, foe: foeOf(l.world, 'boss'), hpMul: l.foe_hp_multiplier * MINI_BOSS_HP })
    queue.sort((a, b) => a.t - b.t)
  }
  const doorEvery = rules.has('door-opens-often') ? 14 : rules.has('door-opens') ? 25 : 0
  const ice = (lowIce ? LOW_ICE_START : l.level === 1 ? BATTLE.start_ice_level_1 : BATTLE.start_ice) + (o.helped ? HELP_ICE : 0)
  const lids = BATTLE.lids + (o.helped ? HELP_LIDS : 0)
  return {
    level: l, rules, modifier: l.modifier, lanes: lanesFor(l.shelves), deck: o.deck.slice(0, deckSize(l)), rng: o.rng,
    t: 0, clock: 0, dur: l.duration_s, held: l.level === 1, ice, lids, maxLids: lids,
    tapCd: 0, tapEnabled: l.modifier !== 'no-tap-move',
    dropTimer: 3, dropEvery, queue, qi: 0,
    units: [], foes: [], shots: [], cubes: [], zones: [], cds: {},
    lastRow: -1, firstToShooter: l.level <= 4 ? 2 : 0, speed: l.modifier === 'fast-foes' ? FAST_FOES : 1,
    doorEvery, doorNext: doorEvery, doorOpenUntil: -1, doorWarned: false,
    coldNext: COLD_EVERY_S, blizzardNext: BLIZZARD_EVERY_S, dark: rules.has('dark'),
    state: 'play', why: '', events: [], nextId: 1, ruleShown: new Set(), spinach: false, soup: false,
  }
}

// ---------- βοηθητικά ----------

const deckEntry = (B: Battle, id: string): CardDef | undefined => B.deck.find((c) => c.id === id)
export const unitAt = (B: Battle, c: number, r: number): Unit | undefined => B.units.find((u) => !u.gone && u.c === c && u.r === r)
const isBoss = (f: Foe): boolean => f.boss
const foeW = (f: Foe): number => (f.boss ? 34 : 18)
const inLanes = (B: Battle, r: number): boolean => B.lanes.includes(r)
export const doorOpen = (B: Battle): boolean => B.t < B.doorOpenUntil

function compact<T>(arr: T[], keep: (x: T) => boolean): void {
  let j = 0
  for (let i = 0; i < arr.length; i++) if (keep(arr[i])) arr[j++] = arr[i]
  arr.length = j
}

export function canPlace(B: Battle, id: string): boolean {
  const d = deckEntry(B, id)
  return !!d && B.state === 'play' && B.ice >= d.cost && !((B.cds[id] ?? 0) > 0)
}

/** Ζεστό: δίπλα σε Φακές σούπα, δεν παγώνει. */
function warm(B: Battle, u: Unit): boolean {
  if (!B.soup) return false
  for (const s of B.units) {
    if (s.gone || s.card.id !== 'lentil-soup') continue
    if (s === u) return true
    if (Math.abs(s.r - u.r) <= num(s.card, 'warm_cells', 1) && Math.abs(s.c - u.c) <= num(s.card, 'warm_cells', 1)) return true
  }
  return false
}

function freeze(B: Battle, u: Unit): boolean {
  if (u.gone || u.oneUse || u.frozen > 0 || warm(B, u)) return false
  u.frozen = FREEZE_TAPS
  B.events.push({ k: 'freeze', unit: u.id })
  return true
}

function zoneAt(B: Battle, kind: ZoneKind, r: number, x: number): Zone | undefined {
  if (B.zones.length === 0) return undefined
  return B.zones.find((z) => z.kind === kind && z.r === r && x >= z.x0 && x <= z.x1 && z.until > B.t)
}

function addZone(B: Battle, kind: ZoneKind, r: number, x0: number, x1: number, dur: number, extra: Partial<Zone> = {}): void {
  B.zones.push({ id: B.nextId++, kind, r, x0, x1, until: B.t + dur, left: 1, dmg: 0, ...extra })
}

/** Φωτίζει το φαγητό; Όχι όσο έχει Σκόρο δίπλα του, στο ίδιο ράφι. */
export function glows(B: Battle, u: Unit): boolean {
  for (const e of B.foes) if (e.def.id === 'moth' && e.r === u.r && e.hp > 0 && !e.gone && Math.abs(e.x - u.x) < MOTH_REACH) return false
  return true
}

/** Μέσα στο φως κάποιου φαγητού του ίδιου ραφιού. */
export const lit = (B: Battle, r: number, x: number): boolean =>
  B.units.some((u) => !u.gone && u.r === r && Math.abs(u.x - x) < LIGHT_R && glows(B, u))

function rule(B: Battle, id: string): void {
  if (B.ruleShown.has(id)) return
  B.ruleShown.add(id)
  B.events.push({ k: 'rule', rule: id })
}

// ---------- εχθροί ----------

function spawnFoe(B: Battle, def: FoeDef, r: number, x: number, hpMul: number): Foe {
  const hp = def.hp * hpMul
  const f: Foe = {
    id: B.nextId++, def, r, x, hp, mx: hp, boss: def.role === 'boss', born: B.t, hit: -9, slowUntil: -9, slowF: 1,
    stunUntil: -9, hop: 0, passes: def.id === 'draft' ? 2 : def.id === 'fly' || def.id === 'smell' ? 1 : 0, over: [], fromR: r, shiftT: -9,
    spew: 5, eat: false, stage: 1, ability: def.id === 'frost' ? 4 : 0, tick: 0, gone: false,
  }
  B.foes.push(f)
  return f
}

/** Θωρακισμένος: Αλουμινόχαρτο / Βαζάκι μέχρι να μείνουν 7 (×πολλαπλασιαστής), Παγωμένη Μούχλα το πρώτο κέλυφος,
 *  Σακουλάκι όλο. Το Πορτοκάλι χτυπά ×4 όσο ισχύει. */
export function armored(f: Foe): boolean {
  const id = f.def.id
  if (id === 'foil' || id === 'jar-mold') return f.hp > f.mx * (7 / 16)
  if (id === 'ice-mold') return f.hp > f.mx * (7 / 9)
  return id === 'no-label-bag'
}

function hurt(B: Battle, f: Foe, d: number, fx = ''): void {
  if (f.hp <= 0 || f.gone) return
  f.hp -= d
  f.hit = B.t
  if (fx) B.events.push({ k: 'hit', x: f.x, y: floorY(f.r) - 30, fx, foe: f.id })
  if (f.def.id === 'thing') {
    const stage = f.hp > f.mx * 0.66 ? 1 : f.hp > f.mx * 0.33 ? 2 : 3
    if (stage > f.stage && f.hp > 0) {
      f.stage = stage
      for (const r of B.lanes) {
        const row = B.units.filter((u) => !u.gone && u.r === r && !u.oneUse && u.frozen === 0)
        if (row.length) freeze(B, row[pick(B.rng, row.length)])
      }
    }
  }
  if (f.hp <= 0) {
    B.events.push({ k: 'die', x: f.x, y: floorY(f.r), foe: f.def.id })
    if (f.def.id === 'no-label-bag') {
      const pool = FOES.filter((x) => x.role === 'basic' || x.role === 'fast')
      spawnFoe(B, pool[pick(B.rng, pool.length)], f.r, f.x, f.mx / f.def.hp)
    }
  }
}

function pushBack(f: Foe, px: number): void {
  f.x = Math.min(SPAWN_X, f.x + px)
}

function stun(B: Battle, f: Foe, s: number): void {
  f.stunUntil = Math.max(f.stunUntil, B.t + s)
}

/** Επιβράδυνση: ισχύει η πιο δυνατή όσο διαρκεί, και παρατείνεται. */
function slow(B: Battle, f: Foe, factor: number, s: number): void {
  if (f.slowUntil <= B.t || factor <= f.slowF) f.slowF = factor
  f.slowUntil = Math.max(f.slowUntil, B.t + s)
}

function pickRow(B: Battle, def: FoeDef): number {
  let r = B.lanes[pick(B.rng, B.lanes.length)]
  for (let i = 0; i < 3 && r === B.lastRow && B.lanes.length > 1; i++) r = B.lanes[pick(B.rng, B.lanes.length)]
  if (def.role === 'boss') r = B.lanes.length >= 2 ? (B.rng() < 0.5 ? 1 : 2) : r
  if (B.firstToShooter > 0) {
    const own = B.units.find((u) => !u.gone && u.card.role === 'shoot')
    if (own) { r = own.r; B.firstToShooter-- }
  }
  if (!inLanes(B, r)) r = B.lanes[0]
  return r
}

// ---------- φαγητά ----------

function makeUnit(B: Battle, d: CardDef, c: number, r: number): Unit {
  const hp = d.hp ?? 1
  const u: Unit = {
    id: B.nextId++, card: d, c, r, x: cx(c), hp, mx: hp, oneUse: d.hp === null,
    cd: 0.5, born: B.t, act: -9, hit: -9, frozen: 0, pending: [], timer: 0, gone: false,
  }
  if (d.id === 'yogurt') u.cd = num(d, 'first_ice_s', 6)
  if (d.id === 'pasta') u.cd = 1
  if (d.id === 'halloumi') u.timer = num(d, 'bounce_every_s', 5)
  return u
}

export function place(B: Battle, id: string, c: number, r: number): Unit | null {
  const d = deckEntry(B, id)
  if (!d || !canPlace(B, id) || c < 0 || c >= COLS || !inLanes(B, r) || unitAt(B, c, r)) return null
  B.ice -= d.cost
  B.cds[id] = d.cooldown_s
  B.held = false
  const u = makeUnit(B, d, c, r)
  B.units.push(u)
  B.events.push({ k: 'place', x: u.x, y: floorY(r), card: id, unit: u.id })
  return u
}

/** «Βγάλ' το»: το φαγητό φεύγει από το ράφι, χωρίς επιστροφή (όπως στο demo). */
export function removeUnit(B: Battle, u: Unit): boolean {
  if (B.state !== 'play' || u.gone || u.oneUse) return false
  u.hp = 0
  u.gone = true
  return true
}

export function grab(B: Battle, cube: Cube): boolean {
  if (cube.got || B.state !== 'play') return false
  cube.got = true
  B.ice += 1
  B.events.push({ k: 'ice', x: cube.x, y: cube.y })
  return true
}

/** Παγωμένο φαγητό: 3 πατήματα σπάνε τον πάγο. */
export function tapIce(B: Battle, u: Unit): boolean {
  if (u.frozen <= 0 || u.gone || B.state !== 'play') return false
  u.frozen--
  B.events.push(u.frozen === 0 ? { k: 'thaw', unit: u.id } : { k: 'crack', unit: u.id, left: u.frozen })
  return true
}

export const tapReady = (B: Battle): boolean => B.tapEnabled && B.tapCd <= 0 && B.state === 'play'

/** Η κίνηση του Ταπ: κλείνει έναν εχθρό στο κουτί, ή 26 ζημιά σε boss. Επαναφόρτιση 22 s. */
export function tapMove(B: Battle, f: Foe): boolean {
  if (!tapReady(B) || f.hp <= 0 || f.gone) return false
  B.tapCd = BATTLE.tap_move_cooldown_s
  B.events.push({ k: 'snap', x: f.x, y: floorY(f.r), r: f.r })
  if (isBoss(f)) hurt(B, f, BATTLE.tap_move_boss_damage)
  else { f.hp = 0; f.gone = true }
  return true
}

function cube(B: Battle, x: number, y: number, to: number): void {
  B.cubes.push({ id: B.nextId++, x, y, to, t: 0, got: false })
}

function shot(B: Battle, u: Unit, kind: string, r: number, dmg: number, extra: Partial<Shot> = {}): Shot {
  const s: Shot = {
    id: B.nextId++, kind, r, x: u.x + 20, y: floorY(u.r) - 38, vx: SHOT_SPEED, dmg, pierce: false, returns: false,
    back: false, minX: u.x - 10, maxX: 420, hits: [], from: u.card.id, targetId: 0, armorMul: 1, splash: 0, splashR: 0,
    knock: 0, toStart: false, dead: false, ...extra,
  }
  B.shots.push(s)
  return s
}

/** Πολλαπλασιαστής ρυθμού: βρεγμένη θέση (Χυμένος Χυμός) −35%, δίπλα σε Σπανάκι +35%. */
function rateOf(B: Battle, u: Unit): number {
  let k = 1
  if (zoneAt(B, 'wet', u.r, u.x)) k /= 1.35
  if (B.spinach) for (const s of B.units) if (!s.gone && s.card.id === 'spinach' && s !== u && s.r === u.r && Math.abs(s.c - u.c) <= num(s.card, 'radius_cells', 1)) { k *= num(s.card, 'rate_multiplier', 1.35); break }
  return k
}

const ahead = (B: Battle, r: number, x: number, range = 999): Foe | undefined => {
  let best: Foe | undefined
  for (const e of B.foes) if (e.r === r && e.hp > 0 && !e.gone && e.x > x && e.x < 392 && e.x < x + range && (!best || e.x < best.x)) best = e
  return best
}

const rowsAround = (B: Battle, r: number, n: number): number[] => {
  const out: number[] = []
  for (let k = r - n; k <= r + n; k++) if (inLanes(B, k)) out.push(k)
  return out
}

/** Μία βολή (ή ριπή) κάρτας βολής, ανάλογα με την κάρτα. */
function fire(B: Battle, u: Unit): void {
  const c = u.card
  const d = (k: string, f: number): number => num(c, k, f)
  u.act = B.t
  switch (c.id) {
    case 'olives': shot(B, u, 'olive-pit', u.r, d('damage', 0.7)); break
    case 'chickpeas': shot(B, u, 'chickpea', u.r, d('damage', 1)); break
    case 'tomato': shot(B, u, 'tomato-blob', u.r, d('damage', 1.2), { splash: d('splash_damage', 0.6), splashR: CW * num(c, 'splash_cells', 0.8) }); break
    case 'corn': {
      const range = CW * num(c, 'range_cells', 2.2)
      const targets = B.foes.filter((e) => e.r === u.r && e.hp > 0 && !e.gone && e.x > u.x && e.x < u.x + range).sort((a, b) => a.x - b.x).slice(0, num(c, 'max_targets', 3))
      for (const e of targets) shot(B, u, 'corn-kernel', u.r, d('damage', 0.9), { targetId: e.id })
      break
    }
    case 'apple': shot(B, u, 'apple-shot', u.r, d('damage', 1), { splash: num(c, 'bounces', 3) }); break
    case 'octopus':
      for (const r of rowsAround(B, u.r, num(c, 'shelves', 1))) shot(B, u, 'ink', r, d('damage', 1), { x: u.x + 12, y: floorY(u.r) - 34 })
      break
    case 'orange': shot(B, u, 'juice-drop', u.r, d('damage', 0.8), { armorMul: num(c, 'armor_multiplier', 4) }); break
    case 'mandarin':
      for (const r of rowsAround(B, u.r, num(c, 'shelves', 1))) shot(B, u, 'mandarin-slice', r, d('damage', 0.7), { returns: true })
      break
    case 'chicken': shot(B, u, 'drumstick', u.r, d('damage', 2.2), { returns: true, maxX: u.x + CW * num(c, 'range_cells', 3.5), vx: 190 }); break
    case 'shrimp': {
      const n = num(c, 'burst', 5)
      shot(B, u, 'shrimp-shot', u.r, d('damage', 0.7))
      for (let i = 1; i < n; i++) u.pending.push(B.t + i * num(c, 'burst_gap_s', 0.12))
      break
    }
    case 'souvlaki': shot(B, u, 'skewer', u.r, d('damage', 1.6), { pierce: true }); break
    default: shot(B, u, 'chickpea', u.r, d('damage', 1))
  }
  B.events.push({ k: 'shot', x: u.x, y: floorY(u.r), card: c.id, unit: u.id })
}

/** Επιπλέον βολή (ριπή Γαρίδας): ίδιο βλήμα, χωρίς νέα ριπή. */
function fireExtra(B: Battle, u: Unit): void {
  u.act = B.t
  shot(B, u, 'shrimp-shot', u.r, num(u.card, 'damage', 0.7))
}

function shooterRange(u: Unit): number {
  const c = u.card
  if (c.id === 'chicken') return CW * num(c, 'range_cells', 3.5)
  if (c.id === 'corn') return CW * num(c, 'range_cells', 2.2)
  return 999
}

function shooterSees(B: Battle, u: Unit): boolean {
  if (u.card.id === 'octopus' || u.card.id === 'mandarin')
    return rowsAround(B, u.r, num(u.card, 'shelves', 1)).some((r) => !!ahead(B, r, u.x))
  return !!ahead(B, u.r, u.x, shooterRange(u))
}

function every(u: Unit): number {
  const c = u.card
  return num(c, 'every_s', 1.3)
}

function actUnit(B: Battle, u: Unit, dt: number): void {
  const c = u.card
  if (u.frozen > 0) return
  const rate = rateOf(B, u)
  u.cd -= dt * rate
  if (u.pending.length) {
    for (let i = u.pending.length - 1; i >= 0; i--) if (u.pending[i] <= B.t) { u.pending.splice(i, 1); fireExtra(B, u) }
  }
  switch (c.role) {
    case 'ice':
      if (u.cd <= 0) {
        u.cd = num(c, 'ice_every_s', 10)
        u.act = B.t
        cube(B, u.x + 14, floorY(u.r) - 50, floorY(u.r) - 16)
      }
      return
    case 'shoot':
      if (u.cd <= 0 && shooterSees(B, u)) {
        u.cd = every(u)
        fire(B, u)
      }
      return
    case 'wall':
      if (c.id === 'halloumi') {
        const biter = B.foes.find((e) => e.eat && e.r === u.r && !e.boss && Math.abs(e.x - u.x) < 40)
        if (biter) {
          u.timer -= dt
          if (u.timer <= 0) {
            u.timer = num(c, 'bounce_every_s', 5)
            pushBack(biter, CW * num(c, 'bounce_cells', 1))
            u.act = B.t
            B.events.push({ k: 'control', x: u.x, y: floorY(u.r) - 30, card: c.id, tx: biter.x, ty: floorY(biter.r) - 30 })
          }
        }
      }
      return
    case 'control': controlUnit(B, u, dt); return
    case 'burst': burstUnit(B, u); return
    case 'support': supportUnit(B, u, dt); return
  }
}

function controlUnit(B: Battle, u: Unit, dt: number): void {
  const c = u.card
  switch (c.id) {
    case 'onion': {
      const far = CW * num(c, 'range_cells', 1.9)
      for (const e of B.foes) {
        if (e.r !== u.r || e.hp <= 0 || e.x <= u.x - 20 || e.x >= u.x + far) continue
        slow(B, e, e.boss ? num(c, 'slow_boss', 0.65) : num(c, 'slow', 0.42), 0.3)
        e.tick += dt
        if (e.tick > 1) { e.tick = 0; hurt(B, e, num(c, 'damage_per_s', 0.5), 'tear') }
      }
      return
    }
    case 'pasta': {
      if (u.cd > 0) return
      const range = CW * num(c, 'range_cells', 4)
      const targets = B.foes.filter((e) => e.r === u.r && e.hp > 0 && !e.gone && e.x > u.x && e.x < u.x + range && e.stunUntil < B.t).sort((a, b) => a.x - b.x).slice(0, 1)
      if (!targets.length) return
      u.cd = num(c, 'every_s', 9)
      u.act = B.t
      for (const e of targets) {
        if (e.boss) slow(B, e, 0.5, num(c, 'boss_slow_s', 2))
        else stun(B, e, num(c, 'hold_s', 4))
        B.events.push({ k: 'control', x: u.x, y: floorY(u.r) - 30, card: c.id, tx: e.x, ty: floorY(e.r) - 30 })
      }
      return
    }
    case 'broccoli': {
      if (B.t - u.born < 0.4) return
      u.act = B.t
      for (const e of B.foes) if (e.r === u.r && e.hp > 0) pushBack(e, CW * (e.boss ? num(c, 'boss_push_cells', 0.4) : num(c, 'push_cells', 1)))
      B.events.push({ k: 'control', x: u.x, y: floorY(u.r) - 40, card: c.id, tx: W, ty: floorY(u.r) - 40 })
      u.hp = 0
      u.gone = true
      return
    }
    case 'peas': {
      if (B.t - u.born < 0.3) return
      const cells = num(c, 'slide_cells', 1.2)
      for (const e of B.foes) if (e.r === u.r && e.hp > 0) pushBack(e, CW * (e.boss ? 0.4 : cells))
      addZone(B, 'slippery', u.r, X0, W, num(c, 'lasts_s', 6))
      B.events.push({ k: 'control', x: u.x, y: floorY(u.r) - 20, card: c.id, tx: W, ty: floorY(u.r) - 20 })
      u.hp = 0
      u.gone = true
      return
    }
    case 'banana': {
      if (B.t - u.born < 0.2) return
      addZone(B, 'peel', u.r, u.x - CW / 2, u.x + CW / 2, 30, { left: num(c, 'targets', 1), dmg: CW * num(c, 'slide_cells', 2) })
      u.hp = 0
      u.gone = true
      return
    }
  }
}

function burstUnit(B: Battle, u: Unit): void {
  const c = u.card
  const age = B.t - u.born
  switch (c.id) {
    case 'pomegranate': {
      if (age <= num(c, 'fuse_s', 0.9)) return
      u.hp = 0
      u.gone = true
      B.events.push({ k: 'boom', x: u.x, y: floorY(u.r) - 30 })
      const R = CW * num(c, 'radius_cells', 1.65)
      for (const e of B.foes) if (Math.abs(e.r - u.r) <= num(c, 'shelves', 1) && Math.abs(e.x - u.x) < R) hurt(B, e, num(c, 'damage', 22))
      return
    }
    case 'watermelon':
      if (age <= num(c, 'delay_s', 0.45)) return
      u.hp = 0
      u.gone = true
      shot(B, u, 'watermelon', u.r, num(c, 'damage', 14), { x: u.x, y: floorY(u.r) - 25, vx: num(c, 'speed_px_s', 165), pierce: true, knock: num(c, 'knockback_px', 34) })
      return
    case 'sardines':
      if (age <= 0.3) return
      u.hp = 0
      u.gone = true
      shot(B, u, 'sardine', u.r, num(c, 'damage', 14), { x: u.x, vx: num(c, 'speed_px_s', 190), pierce: true })
      B.events.push({ k: 'shot', x: u.x, y: floorY(u.r), card: c.id, unit: u.id })
      return
    case 'salmon':
      if (age <= 0.3) return
      u.hp = 0
      u.gone = true
      shot(B, u, 'salmon-shot', u.r, 0, { x: u.x, vx: num(c, 'speed_px_s', 150), pierce: true, toStart: true })
      B.events.push({ k: 'shot', x: u.x, y: floorY(u.r), card: c.id, unit: u.id })
      return
  }
}

function supportUnit(B: Battle, u: Unit, dt: number): void {
  const c = u.card
  if (c.id === 'strawberries') {
    const heal = num(c, 'heal_per_s', 1.2) * dt
    for (const o of B.units) {
      if (o.gone || o === u || o.oneUse) continue
      const near = (o.r === u.r && Math.abs(o.c - u.c) <= num(c, 'radius_cells', 1))
      if (near && o.hp < o.mx) o.hp = Math.min(o.mx, o.hp + heal)
    }
  }
  // Φακές σούπα (ζεστό) και Σπανάκι (ρυθμός) δρουν μέσω warm() / rateOf().
}

// ---------- βλήματα ----------

function stepShots(B: Battle, dt: number): void {
  for (const s of B.shots) {
    if (s.dead) continue
    if (s.targetId && !B.foes.some((t) => t.id === s.targetId && t.hp > 0 && !t.gone)) s.targetId = 0
    s.x += s.vx * dt * (s.back ? -1 : 1)
    if (s.kind === 'ink') s.y += (floorY(s.r) - 34 - s.y) * Math.min(1, dt * 9)
    if (!s.back && s.x >= s.maxX) {
      if (s.returns) { s.back = true; s.hits.length = 0 } else { s.dead = true; continue }
    }
    if (s.back && s.x <= s.minX) { s.dead = true; continue }
    for (const e of B.foes) {
      if (s.dead) break
      if (e.r !== s.r || e.hp <= 0 || e.gone) continue
      if (s.targetId && e.id !== s.targetId) continue
      const w = foeW(e)
      if (s.x <= e.x - w || s.x >= e.x + w) continue
      if (s.hits.includes(e.id)) continue
      s.hits.push(e.id)
      shotHits(B, s, e)
    }
  }
  compact(B.shots, (s) => !s.dead && s.x < 430 && s.x > 0)
}

function shotHits(B: Battle, s: Shot, e: Foe): void {
  if (s.kind === 'watermelon') {
    hurt(B, e, s.dmg, '')
    if (e.boss) { s.dead = true; B.events.push({ k: 'boom', x: s.x, y: s.y }) } else pushBack(e, s.knock)
    return
  }
  if (s.toStart) {
    if (e.boss) pushBack(e, CW * 1.5)
    else e.x = SPAWN_X
    return
  }
  const dmg = s.dmg * (armored(e) ? s.armorMul : 1)
  hurt(B, e, dmg, s.kind)
  if (s.kind === 'tomato-blob' && s.splash) {
    for (const o of B.foes) if (o !== e && o.r === e.r && o.hp > 0 && Math.abs(o.x - e.x) < s.splashR) hurt(B, o, s.splash, 'tomato-blob')
  }
  if (s.kind === 'apple-shot' && s.splash > 1) {
    // Αναπηδά στον πλησιέστερο άλλο εχθρό (έως 90 px), μέχρι 3 χτυπήματα συνολικά.
    const done = [e.id]
    let from = e
    for (let i = 1; i < s.splash; i++) {
      let best: Foe | undefined
      let bd = 90
      for (const o of B.foes) {
        if (o.hp <= 0 || o.gone || done.includes(o.id)) continue
        const dd = Math.hypot(o.x - from.x, (o.r - from.r) * RH)
        if (dd < bd) { bd = dd; best = o }
      }
      if (!best) break
      done.push(best.id)
      hurt(B, best, s.dmg, 'apple-shot')
      from = best
    }
  }
  if (!s.pierce) {
    if (s.returns && !s.back) { s.back = true; s.hits.length = 0; s.hits.push(e.id) } else s.dead = true
  }
}

// ---------- κανόνες κόσμων ----------

function stepRules(B: Battle): void {
  if (B.doorEvery && !B.held) {
    if (!B.doorWarned && B.clock >= B.doorNext - DOOR_WARN_S) { B.doorWarned = true; B.events.push({ k: 'door', phase: 'warn' }) }
    if (B.clock >= B.doorNext) {
      B.doorOpenUntil = B.t + DOOR_OPEN_S
      B.doorNext += B.doorEvery
      B.doorWarned = false
      rule(B, B.rules.has('door-opens-often') ? 'door-opens-often' : 'door-opens')
      B.events.push({ k: 'door', phase: 'open' })
    }
    if (B.doorOpenUntil > 0 && B.t >= B.doorOpenUntil) { B.doorOpenUntil = -1; B.events.push({ k: 'door', phase: 'close' }) }
  }
  if (B.rules.has('cold') && B.clock >= B.coldNext) {
    B.coldNext += COLD_EVERY_S
    const pool = B.units.filter((u) => !u.gone && !u.oneUse && u.frozen === 0 && !warm(B, u))
    if (pool.length && freeze(B, pool[pick(B.rng, pool.length)])) rule(B, 'cold')
  }
  if (B.rules.has('blizzard') && B.clock >= B.blizzardNext) {
    B.blizzardNext += BLIZZARD_EVERY_S
    const r = B.lanes[pick(B.rng, B.lanes.length)]
    let any = false
    for (const u of B.units) if (u.r === r && freeze(B, u)) any = true
    if (any) rule(B, 'blizzard')
  }
  const dark = B.rules.has('dark') || (B.rules.has('blackout') && B.clock >= B.dur / 2)
  if (dark && !B.dark) rule(B, B.rules.has('dark') ? 'dark' : 'blackout')
  B.dark = dark
}

// ---------- εχθροί: κίνηση, δάγκωμα, ικανότητες ----------

function stepFoes(B: Battle, dt: number): void {
  const frozenTime = doorOpen(B)
  for (const e of B.foes) {
    if (e.hp <= 0 || e.gone) continue
    if (frozenTime) { e.eat = false; continue }
    abilities(B, e, dt)
    if (B.t < e.stunUntil) { e.eat = false; continue }
    const w = foeW(e)
    let b: Unit | undefined
    for (const u of B.units) {
      if (u.gone || u.oneUse || u.r !== e.r || u.hp <= 0 || e.over.includes(u.id)) continue
      if (e.x - w < u.x + 24 && e.x > u.x - 12) { b = u; break }
    }
    e.eat = false
    const away = b && e.passes > 0 && e.def.id === 'draft' ? freeRow(B, e, w) : null
    if (away !== null) {                                       // Κρύο Ρεύμα: αλλάζει ράφι αντί να περάσει
      e.fromR = e.r
      e.shiftT = B.t
      e.r = away
      e.passes--
    } else if (b && e.passes > 0 && e.def.id !== 'draft') {
      e.over.push(b.id)
      e.passes--
      e.hop = 1
    } else if (b) {
      e.eat = true
      b.hp -= e.def.bite_per_s * dt
      b.hit = B.t
      if (b.hp <= 0 && !b.gone) unitEaten(B, b)
    } else {
      const run = e.def.id === 'cockroach' && B.dark && !lit(B, e.r, e.x) ? ROACH_RUN : 1
      const slowK = B.t < e.slowUntil ? e.slowF : 1
      const zoneK = zoneAt(B, 'slippery', e.r, e.x) ? 0.6 : 1
      e.x -= e.def.speed_px_s * (e.hop > 0 ? 3 : 1) * slowK * zoneK * run * B.speed * dt
      const peel = zoneAt(B, 'peel', e.r, e.x)
      if (peel && peel.left > 0) {
        pushBack(e, e.boss ? CW * 0.5 : peel.dmg)
        peel.left--
        if (peel.left <= 0) peel.until = B.t
      }
    }
    if (e.hop > 0) e.hop -= dt
    if (e.x < BREACH_X) {
      if (!e.boss && B.lids > 0) {
        B.lids--
        e.hp = 0
        e.gone = true
        B.events.push({ k: 'save', x: TAP_X + 9, y: floorY(e.r), r: e.r, lids: B.lids })
      } else {
        B.state = 'lose'
        B.why = e.boss ? 'boss' : e.def.id
        B.events.push({ k: 'lose', why: B.why })
        return
      }
    }
  }
}

/** Διπλανό ράφι χωρίς φαγητό μπροστά στον εχθρό· null αν και τα δύο είναι πιασμένα. */
function freeRow(B: Battle, e: Foe, w: number): number | null {
  const free = [e.r - 1, e.r + 1].filter((r) => inLanes(B, r)
    && !B.units.some((u) => !u.gone && !u.oneUse && u.hp > 0 && u.r === r && e.x - w < u.x + 24 && e.x > u.x - 12))
  return free.length ? free[pick(B.rng, free.length)] : null
}

function unitEaten(B: Battle, b: Unit): void {
  b.gone = true
  B.events.push({ k: 'eaten', x: b.x, y: floorY(b.r), card: b.card.id })
  if (b.card.id === 'egg') {
    const hold = num(b.card, 'on_break_stick_s', 4)
    B.foes.filter((e) => e.r === b.r && e.hp > 0 && Math.abs(e.x - b.x) < CW).slice(0, num(b.card, 'stick_targets', 3)).forEach((e) => stun(B, e, e.boss ? hold / 3 : hold))
    B.events.push({ k: 'control', x: b.x, y: floorY(b.r) - 20, card: 'egg', tx: b.x, ty: floorY(b.r) - 20 })
  }
}

function abilities(B: Battle, e: Foe, dt: number): void {
  const id = e.def.id
  if (id === 'spill') {
    const c = colAt(e.x)
    if (c >= 0 && c < COLS && !zoneAt(B, 'wet', e.r, cx(c))) addZone(B, 'wet', e.r, cx(c) - CW / 2, cx(c) + CW / 2, 6)
  }
  if (id === 'frost') {
    e.ability -= dt
    if (e.ability <= 0) {
      e.ability = 7
      const target = B.units.filter((u) => !u.gone && u.r === e.r && u.x < e.x && e.x - u.x < CW * 1.5).sort((a, b) => b.x - a.x)[0]
      if (target) freeze(B, target)
    }
  }
  if (e.boss && (id === 'leftover' || id === 'august-tupper')) {
    e.spew -= dt
    if (e.spew <= 0 && e.x < 370) {
      e.spew = BOSS_SPEW_S
      const child = id === 'leftover' ? foeDef('mold') : foeDef('mini-mold')
      for (const r of [e.r - 1, e.r + 1]) if (inLanes(B, r)) {
        const f = spawnFoe(B, child, r, e.x - 8, B.level.foe_hp_multiplier)
        B.events.push({ k: 'spawn', foe: f.def.id, r, first: false })
      }
    }
  }
}

// ---------- βήμα ----------

export function step(B: Battle, dt: number = DT): void {
  if (B.state !== 'play') return
  B.t += dt
  for (const k in B.cds) if (B.cds[k] > 0) B.cds[k] -= dt
  if (B.tapCd > 0) B.tapCd -= dt
  if (!B.held) B.clock += dt
  if (!B.held) {
    B.dropTimer -= dt
    if (B.dropTimer <= 0) {
      B.dropTimer = B.dropEvery
      const r = B.lanes[pick(B.rng, B.lanes.length)]
      cube(B, X0 + 20 + B.rng() * 270, -14, floorY(r) - 16)
    }
  }
  stepRules(B)
  while (B.qi < B.queue.length && B.queue[B.qi].t <= B.clock) {
    const q = B.queue[B.qi++]
    const r = pickRow(B, q.foe)
    B.lastRow = r
    const n = q.foe.role === 'swarm' ? 3 : 1
    for (let i = 0; i < n; i++) spawnFoe(B, q.foe, r, SPAWN_X + i * 24, q.hpMul)
    const first = !B.ruleShown.has(q.foe.id)
    rule(B, q.foe.id)
    B.events.push({ k: 'spawn', foe: q.foe.id, r, first })
  }
  for (const c of B.cubes) { c.t += dt; if (c.y < c.to) c.y = Math.min(c.to, c.y + CUBE_FALL * dt) }
  compact(B.cubes, (c) => !c.got && c.t < BATTLE.falling_ice_lifetime_s)
  B.spinach = false
  B.soup = false
  for (const u of B.units) {
    if (u.gone) continue
    if (u.card.id === 'spinach') B.spinach = true
    else if (u.card.id === 'lentil-soup') B.soup = true
  }
  for (const u of B.units) if (!u.gone) actUnit(B, u, dt)
  compact(B.units, (u) => !u.gone)
  stepShots(B, dt)
  stepFoes(B, dt)
  if (B.state !== 'play') return
  compact(B.foes, (e) => e.hp > 0 && !e.gone)
  compact(B.units, (u) => !u.gone)
  compact(B.zones, (z) => z.until > B.t)
  if (B.clock >= B.dur) { B.state = 'win'; B.events.push({ k: 'win' }) }
}

/** Τρέχει τη μάχη `seconds` δευτερόλεπτα με σταθερό βήμα (tests, εργαλεία). */
export function advance(B: Battle, seconds: number): void {
  const n = Math.round(seconds / DT)
  for (let i = 0; i < n && B.state === 'play'; i++) step(B, DT)
}

export const isOneUse = (c: CardDef): boolean => c.hp === null
