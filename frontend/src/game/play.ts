// Μία μάχη στην οθόνη (S15): φάσεις (έτοιμο → πόρτα → μάχη → τέλος), tutorial, λόγια του Ταπ, είσοδος (δάχτυλο,
// πληκτρολόγιο), και μετάφραση των γεγονότων της μηχανής σε εφέ και ήχους. Χωρίς Vue και χωρίς DOM: η BattleView
// καλεί tick() με σταθερό βήμα και ζωγραφίζει με το render/renderer.ts. Ίδια αίσθηση με το demo (tick/events/boardAt).
import { GAME, fill } from '@/lib/copy'
import {
  canPlace, cx, DT, floorY, grab, place, removeUnit, step, tapIce, tapMove, tapReady, unitAt, X0, CW, TOP, RH, COLS, TAP_X,
  createBattle, type Battle,
} from './engine'
import { mulberry32, type Rng } from './rng'
import type { CardDef, Foe, GameEvent, LevelDef, Unit } from './types'
import { Particles } from './render/particles'
import type { SoundKey } from './sound'

export type Phase = 'ready' | 'door' | 'run' | 'over'

export interface SessionOptions {
  level: LevelDef
  deck: CardDef[]
  seed: number
  helped?: boolean
  calm?: boolean
  sound?: (k: SoundKey) => void
}

const DOOR_SLIDE_S = 0.38
const DOOR_HOLD_S = 1.9
const SAY_RULE_S = 5
/** Ακτίνα αφής για το παγάκι που πέφτει (λογικά px). */
export const CUBE_HIT_R = 27

const COL = {
  place: ['#C9D8F5'], hit: ['#EBC57A', '#6FA84F'], ink: ['#3A2A6A', '#5A46A0'], tear: ['#8FD6FF', '#E3B5F0'],
  die: ['#6FA84F', '#4E8537'], smell: ['#D5CF5A'], boss: ['#6E8F3C', '#A9573A', '#C9BE8C'], frost: ['#CFEFFF', '#FFFFFF'],
  boom: ['#D42F45', '#A3162E', '#FFD9DE'], eaten: ['#F4F7FF', '#C9D8F5'], spew: ['#8DB54B'],
  ice: ['#A9E1FF', '#FFFFFF'],
} as const
const FREEZER_FOES = new Set(['ice-mold', 'crystal', 'no-label-bag', 'draft', 'frost', 'thing'])
const MOLDS = new Set(['mold', 'foil', 'mini-mold', 'jar-mold', 'ice-mold', 'leftover', 'august-tupper'])
const BEAM: Record<string, [string, SoundKey]> = { pasta: ['noodle', 'whoosh'], broccoli: ['shout', 'whoosh'], peas: ['pea', 'roll'], halloumi: ['puff', 'thud'], egg: ['egg-splat', 'thud'] }

function minutes(s: string): number {
  const [h, m] = s.split(':').map(Number)
  return h * 60 + m
}

export class Session {
  readonly B: Battle
  readonly level: LevelDef
  readonly fx: Particles
  readonly calmStart: boolean
  calm: boolean
  phase: Phase = 'ready'
  /** Χρόνος οθόνης (s), για αναπνοή, βήματα, αναβοσβήσματα. Τρέχει μόνο όταν δεν υπάρχει παύση. */
  time = 0
  door = 0
  light = 1
  shake = 0
  sel: string | null = null
  pop: number | null = null
  say = ''
  sayT = 0
  tut = 0
  end = 0
  speed = 1
  jump: { x: number; y: number; t: number } | null = null
  cursor = { c: 0, r: 0 }
  cursorOn = false
  hover: { x: number; y: number } | null = null
  /** Πόρτα του κανόνα «ανοίγει η πόρτα»: none / warn / open / slam, και πόση ώρα είναι σε αυτή. */
  doorRule: 'none' | 'warn' | 'open' | 'slam' = 'none'
  doorRuleT = 0
  /** Για το aria-live της BattleView. */
  live = ''
  readonly opened = new Map<number, number>()      // boss Τάπερ: πότε άνοιξε το καπάκι
  private readonly rnd: Rng
  private readonly sound: (k: SoundKey) => void
  private grabbed = 0
  private taught = new Set<string>()
  private clockMin = -1
  private clockStr = ''
  private readonly clock0: number
  private readonly clockSpan: number

  constructor(o: SessionOptions) {
    this.level = o.level
    this.B = createBattle({ level: o.level, deck: o.deck, rng: mulberry32(o.seed), helped: o.helped })
    this.rnd = mulberry32((o.seed ^ 0x9e3779b9) >>> 0)
    this.sound = o.sound ?? (() => {})
    this.calm = this.calmStart = !!o.calm
    this.fx = new Particles(320)
    this.fx.calm = this.calm
    this.cursor.r = this.B.lanes[0]
    const a = minutes(o.level.clock[0])
    let b = minutes(o.level.clock[1])
    if (b <= a) b += 24 * 60
    this.clock0 = a
    this.clockSpan = b - a
  }

  setCalm(c: boolean): void {
    this.calm = c
    this.fx.calm = c
    if (c) { this.shake = 0; this.fx.clear() }
  }

  /** «Κλείσε την πόρτα». Με μείωση κίνησης η πόρτα κόβει αντί να γλιστράει. */
  start(): void {
    if (this.phase !== 'ready') return
    this.phase = 'door'
    this.door = this.calm ? 1 : 0
  }

  talk(s: string, d = 4): void { this.say = s; this.sayT = d; this.live = s }

  /** Ένα βήμα οθόνης (DT). Η μηχανή τρέχει `speed` βήματα (DevPanel ×4). */
  tick(dt: number = DT): void {
    const B = this.B
    this.time += dt
    if (this.phase === 'door') {
      this.door += dt / DOOR_SLIDE_S
      if (this.door >= 1 && this.light) {
        this.light = 0
        this.sound('door')
        if (!this.calm) this.shake = 1
      }
      if (this.door >= DOOR_HOLD_S || (this.calm && this.door >= 1.3)) {
        this.phase = 'run'
        this.door = 0
        this.intro()
      }
    }
    if (this.phase === 'run') {
      for (let i = 0; i < this.speed && B.state === 'play'; i++) step(B, dt)
      this.events()
      this.tutorial()
      if (B.state !== 'play') { this.phase = 'over'; this.end = 0; this.sel = null; this.pop = null; this.say = '' }
    }
    if (this.phase === 'over') {
      this.end += dt
      if (B.state === 'win') this.light = Math.min(1, this.light + dt * 3)
    }
    if (this.sayT > 0) { this.sayT -= dt; if (this.sayT <= 0) this.say = '' }
    this.shake = Math.max(0, this.shake - dt * 4)
    this.doorRuleT += dt
    if (this.doorRule === 'slam' && this.doorRuleT > DOOR_HOLD_S) this.doorRule = 'none'
    this.fx.step(dt)
    if (this.jump) { this.jump.t += dt; if (this.jump.t > 0.9) this.jump = null }
  }

  private intro(): void {
    if (this.level.level === 1 && this.B.deck.some((c) => c.id === 'olives')) this.talk(GAME.tutorial.pick_card, 99)
  }

  private tutorial(): void {
    const B = this.B
    const n = this.level.level
    if (n > 4 || this.phase !== 'run') return
    if (n === 1) {
      if (this.tut === 0 && this.sel === 'olives') { this.tut = 1; this.talk(GAME.tutorial.place, 99) }
      else if (this.tut <= 1 && B.units.length) { this.tut = 2; this.say = '' }
      else if (this.tut === 2 && B.cubes.some((c) => c.y > 30)) { this.tut = 3; this.talk(GAME.tutorial.ice, 99) }
      else if (this.tut === 3 && this.grabbed > 0) { this.tut = 4; this.talk(GAME.tutorial.coming, 4) }
      else if (this.tut === 4 && B.clock > 12) {
        const y = B.deck.find((c) => c.id === 'yogurt')
        if (y && B.ice >= y.cost && !B.units.some((u) => u.card.id === 'yogurt')) { this.tut = 5; this.talk(GAME.tutorial.yogurt, 5) }
      }
    }
    if (n >= 2 && !this.taught.has('tap') && !this.say && tapReady(B) && B.foes.some((f) => f.hp > 0 && f.x < cx(1))) {
      this.taught.add('tap')
      this.talk(GAME.tutorial.tap, 5)
    }
  }

  private events(): void {
    const B = this.B
    const ev = B.events
    for (let i = 0; i < ev.length; i++) this.onEvent(ev[i])
    ev.length = 0
  }

  private onEvent(e: GameEvent): void {
    const fx = this.fx
    const r = this.rnd
    switch (e.k) {
      case 'place':
        this.sound(e.card === 'watermelon' ? 'roll' : 'place')
        fx.puff(e.x, e.y - 4, COL.place, 6, 60, r)
        fx.stamp(e.x, e.y - 10, 'puff', 0.3)
        break
      case 'shot': this.sound('shot'); break
      case 'hit':
        this.sound('hit')
        fx.puff(e.x, e.y, e.fx === 'ink' ? COL.ink : e.fx === 'tear' ? COL.tear : COL.hit, 4, 70, r)
        break
      case 'die': {
        this.sound('die')
        const boss = e.foe === 'leftover' || e.foe === 'august-tupper' || e.foe === 'thing'
        fx.puff(e.x, e.y - 24, e.foe === 'smell' ? COL.smell : boss ? COL.boss : FREEZER_FOES.has(e.foe) ? COL.frost : COL.die, boss ? 40 : 12, boss ? 190 : 110, r)
        if (MOLDS.has(e.foe)) fx.sprites(e.x, e.y - 24, 'mold-bit', boss ? 6 : 2, 90, r)
        break
      }
      case 'boom':
        this.sound('boom')
        fx.puff(e.x, e.y, COL.boom, 34, 230, r)
        fx.ring(e.x, e.y, 105, 0.35, '#FFD9DE')
        if (!this.calm) this.shake = 1
        break
      case 'ice': this.sound('ice'); this.grabbed++; fx.puff(e.x, e.y, COL.ice, 6, 70, r); break
      case 'save':
        this.sound('save')
        this.jump = { x: e.x, y: e.y, t: 0 }
        if (!this.calm) this.shake = 0.6
        if (e.lids <= 2) this.talk(e.lids === 2 ? GAME.tap_lines.save_2 : e.lids === 1 ? GAME.tap_lines.save_1 : GAME.tap_lines.save_0, 3.5)
        break
      case 'snap':
        this.sound('snap')
        this.jump = { x: e.x, y: e.y, t: 0 }
        if (!this.calm) this.shake = 0.6
        break
      case 'eaten': this.sound('eaten'); fx.puff(e.x, e.y - 20, COL.eaten, 9, 90, r); fx.sprites(e.x, e.y - 20, 'crumb', 4, 80, r); break
      case 'spawn':
        if (!e.first) {
          for (const f of this.B.foes) if (f.boss && f.def.id === 'august-tupper') this.opened.set(f.id, this.time)
          this.sound('spew')
          for (const f of this.B.foes) if (f.boss) { fx.puff(f.x, floorY(f.r) - 30, COL.spew, 14, 130, r); break }
        }
        break
      case 'rule': {
        const line = GAME.tap_lines[e.rule]
        if (line) this.talk(line, SAY_RULE_S)
        break
      }
      case 'door':
        if (e.phase === 'warn') { this.doorRule = 'warn'; this.doorRuleT = 0 }
        if (e.phase === 'open') { this.doorRule = 'open'; this.doorRuleT = 0; this.sound('whoosh') }
        if (e.phase === 'close') { this.doorRule = 'slam'; this.doorRuleT = 0; this.sound('door'); if (!this.calm) this.shake = 0.8 }
        break
      case 'freeze': {
        this.sound('thud')
        const u = this.unit(e.unit)
        if (u) fx.sprites(u.x, floorY(u.r) - 40, 'snow', 5, 70, r)
        break
      }
      case 'crack': this.sound('hit'); break
      case 'thaw': {
        this.sound('whoosh')
        const u = this.unit(e.unit)
        if (u) fx.puff(u.x, floorY(u.r) - 30, COL.ice, 10, 90, r)
        break
      }
      case 'control': {
        const b = BEAM[e.card]
        if (b) { this.sound(b[1]); if (e.card === 'egg' || e.card === 'halloumi') fx.stamp(e.x, e.y, b[0], 0.35); else fx.beam(e.x, e.y, e.tx, e.ty, b[0], 0.35) }
        break
      }
      case 'win': this.sound('win'); break
      case 'lose': this.sound('lose'); break
    }
  }

  private unit(id: number): Unit | undefined {
    for (const u of this.B.units) if (u.id === id) return u
    return undefined
  }

  // ---------- είσοδος ----------

  selectCard(id: string): boolean {
    if (this.phase !== 'run') return false
    this.pop = null
    if (this.sel === id) { this.sel = null; return true }
    if (!canPlace(this.B, id)) return false
    this.sel = id
    const d = this.B.deck.find((x) => x.id === id)
    if (d) this.live = fill(GAME.battle.card_label, { name: d.name_el, cost: d.cost, effect: d.effect_el })
    return true
  }

  toggleTap(): void {
    if (this.phase !== 'run') return
    this.pop = null
    if (this.sel === 'tap') { this.sel = null; return }
    if (!tapReady(this.B)) return
    this.sel = 'tap'
    this.live = GAME.battle.tap_pick
  }

  /** Πάτημα στο ταμπλό (λογικές μονάδες 390 × 456). Σειρά ελέγχων όπως το boardAt() του demo. */
  pointer(x: number, y: number): void {
    const B = this.B
    if (this.phase !== 'run') return
    if (this.pop !== null) { this.pop = null; return }
    if (this.sel === 'tap') {
      let best: Foe | null = null
      let bd = 1e9
      for (const f of B.foes) {
        if (f.hp <= 0 || f.gone) continue
        const fy = floorY(f.r) - 28
        const d = Math.hypot(f.x - x, fy - y)
        if (d < (f.boss ? 60 : 48) && d < bd) { bd = d; best = f }
      }
      if (best && tapMove(B, best)) this.sel = null
      return
    }
    for (const c of B.cubes) if (!c.got && Math.hypot(c.x - x, c.y - y) < CUBE_HIT_R) { grab(B, c); return }
    const col = Math.floor((x - X0) / CW)
    const row = Math.floor((y - TOP) / RH)
    if (col < 0 || col >= COLS || row < 0 || row > 3) return
    this.cell(col, row)
  }

  private cell(col: number, row: number): void {
    const B = this.B
    const u = unitAt(B, col, row)
    if (u && u.frozen > 0) { tapIce(B, u); return }
    if (this.sel && !u) {
      const placed = place(B, this.sel, col, row)
      if (placed) { this.live = fill(GAME.battle.cell_food, { r: row + 1, c: col + 1, name: placed.card.name_el }); this.sel = null }
      return
    }
    if (u && !u.oneUse) { this.sel = null; this.pop = u.id }
  }

  popUnit(): Unit | null {
    if (this.pop === null) return null
    const u = this.unit(this.pop)
    if (!u || u.gone) { this.pop = null; return null }
    return u
  }
  removePop(): void { const u = this.popUnit(); if (u && removeUnit(this.B, u)) this.pop = null }
  cancel(): void { this.sel = null; this.pop = null }

  /** Πληκτρολόγιο: βελάκια μετακινούν τον κέρσορα στα ενεργά ράφια. */
  moveCursor(dc: number, dr: number): void {
    const lanes = this.B.lanes
    this.cursorOn = true
    this.cursor.c = Math.max(0, Math.min(COLS - 1, this.cursor.c + dc))
    const i = Math.max(0, Math.min(lanes.length - 1, lanes.indexOf(this.cursor.r) + dr))
    this.cursor.r = lanes[i] ?? lanes[0]
    const u = unitAt(this.B, this.cursor.c, this.cursor.r)
    this.live = u ? fill(GAME.battle.cell_food, { r: this.cursor.r + 1, c: this.cursor.c + 1, name: u.card.name_el }) + (u.frozen > 0 ? `, ${GAME.battle.frozen}` : '')
      : fill(GAME.battle.cell, { r: this.cursor.r + 1, c: this.cursor.c + 1 })
  }

  /** Enter στον κέρσορα: παγάκι μέσα στη θέση → μάζεμα· Ταπ → ο πιο κοντινός εχθρός του ραφιού· αλλιώς ό,τι κάνει το πάτημα. */
  enterCursor(): void {
    const B = this.B
    if (this.phase !== 'run') return
    this.cursorOn = true
    const { c, r } = this.cursor
    const x = cx(c)
    if (this.sel === 'tap') {
      let best: Foe | null = null
      for (const f of B.foes) if (f.r === r && f.hp > 0 && !f.gone && (!best || Math.abs(f.x - x) < Math.abs(best.x - x))) best = f
      if (best && tapMove(B, best)) this.sel = null
      return
    }
    for (const cu of B.cubes) if (!cu.got && Math.abs(cu.x - x) < CW / 2 + 6 && Math.abs(cu.to - (floorY(r) - 16)) < 1 && cu.y > TOP) { grab(B, cu); return }
    if (this.pop !== null) { this.pop = null; return }
    this.cell(c, r)
  }

  /** Θέση του Ταπ (δίπλα στο χαμηλότερο ενεργό ράφι). */
  tapHome(): { x: number; y: number } {
    return { x: TAP_X, y: floorY(this.B.lanes[this.B.lanes.length - 1]) }
  }

  /** Ρολόι της πίστας («08:00» → «14:00»), ξαναχτίζεται μόνο όταν αλλάζει λεπτό. */
  clockText(): string {
    const B = this.B
    const m = Math.floor(this.clock0 + this.clockSpan * Math.min(1, B.clock / B.dur))
    if (m !== this.clockMin) {
      this.clockMin = m
      const mm = ((m % 1440) + 1440) % 1440
      this.clockStr = `${String(Math.floor(mm / 60)).padStart(2, '0')}:${String(mm % 60).padStart(2, '0')}`
    }
    return this.clockStr
  }

  /** DevPanel: νίκη / ήττα τώρα. */
  forceEnd(win: boolean): void {
    const B = this.B
    if (B.state !== 'play') return
    if (this.phase !== 'run') this.phase = 'run'
    B.state = win ? 'win' : 'lose'
    if (!win) B.why = 'dev'
    B.events.push(win ? { k: 'win' } : { k: 'lose', why: 'dev' })
  }
}
