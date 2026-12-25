// Ζωγραφίζει μία Session σε canvas 2D. Σειρά: ταμπλό, πιασμένα ράφια, ράφια, (ζώνες), σκιές, φαγητά, εχθροί, βλήματα,
// σκιά άκρης, Ταπ, παγάκια που πέφτουν, σωματίδια, επικαλύψεις (σκοτάδι, ήττα, πόρτα). Τα SVG του κόσμου γίνονται
// raster μία φορά ανά μέγεθος (offscreen canvas). Sprites: [x, y, w, h, ax, ay] σε κλίμακα 3, σχέδιο στο X − ax/3·s.
// Κίνηση από μετασχηματισμούς όπως στο demo: squash, αναπνοή, `act` 0,2 s, κλίση, walk 4 fps, bite 6 fps, τράνταγμα.
// Στο hot path δεν φτιάχνονται αντικείμενα (εκτός από ό,τι κάνει ο ίδιος ο browser): τα sprites λύνονται μία φορά ανά id.
import { armored, cx, floorY, glows, H, LIGHT_R, TAP_X, unitAt, W, X0, CW, COLS, doorOpen, tapReady } from '../engine'
import { num } from '../cards'
import type { Battle } from '../engine'
import type { Foe, Unit } from '../types'
import type { Session } from '../play'
import { PKind } from './particles'
import type { Atlas, BattleAssets, SpriteEntry } from './assets'

const INK = '#0B1230'
const ORANGE = '#FF5A1F'
const DASH: number[] = [7, 6]
const DASH_TAP: number[] = [6, 5]
const NO_DASH: number[] = []
const FOOD_S = 1.08

interface FoodSprites { idle: SpriteEntry; idle2?: SpriteEntry; act?: SpriteEntry; dmg1?: SpriteEntry; dmg2?: SpriteEntry; swell?: SpriteEntry }
interface FoeFrames { walk: SpriteEntry[]; bite: SpriteEntry[] }
interface FoeSprites { base: FoeFrames; bare?: FoeFrames; open?: SpriteEntry; stages?: FoeFrames[] }

export interface DrawOptions {
  /** false όσο είναι ανοιχτή η Βοήθεια: ο Ταπ δεν εμφανίζεται ποτέ δίπλα στις γραμμές βοήθειας (κανόνας 9). */
  showTap: boolean
}

/** Κρύο Ρεύμα: η μηχανή το αλλάζει ράφι αμέσως, στην οθόνη γλιστρά για 0,3 s. */
function shiftY(B: Battle, e: Foe, calm: boolean): number {
  const p = (B.t - e.shiftT) / 0.3
  return calm || p >= 1 ? 0 : (floorY(e.fromR) - floorY(e.r)) * (1 - p) * (1 - p)
}

export class Renderer {
  private readonly ctx: CanvasRenderingContext2D
  private k = 1
  private bg: HTMLCanvasElement | null = null
  private edge: HTMLCanvasElement | null = null
  private dark: HTMLCanvasElement | null = null
  private darkCtx: CanvasRenderingContext2D | null = null
  private hole: HTMLCanvasElement | null = null
  private door: HTMLCanvasElement | null = null
  private beam: HTMLCanvasElement | null = null
  private readonly foodCache = new Map<string, FoodSprites>()
  private readonly foeCache = new Map<string, FoeSprites>()

  constructor(private readonly canvas: HTMLCanvasElement, private readonly A: BattleAssets, private lanes: readonly number[]) {
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('canvas 2d')
    this.ctx = ctx
  }

  /** Μέγεθος σε CSS px και DPR (μέγιστο 3). Ξαναφτιάχνει τα στατικά layers μόνο αν άλλαξε το μέγεθος σε pixel. */
  resize(cssW: number, dpr: number): void {
    const d = Math.min(3, Math.max(1, dpr || 1))
    const pw = Math.max(1, Math.round(cssW * d))
    const ph = Math.round(pw * H / W)
    if (this.canvas.width === pw && this.canvas.height === ph && this.bg) return
    this.canvas.width = pw
    this.canvas.height = ph
    this.k = pw / W
    this.buildLayers()
  }

  private layer(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
    const c = document.createElement('canvas')
    c.width = Math.max(1, Math.round(w * this.k))
    c.height = Math.max(1, Math.round(h * this.k))
    const x = c.getContext('2d')!
    x.setTransform(this.k, 0, 0, this.k, 0, 0)
    return [c, x]
  }

  private buildLayers(): void {
    const { world } = this.A
    const [bg, b] = this.layer(W, H)
    b.drawImage(world.board, 0, 0, W, H)
    for (let r = 0; r < 4; r++) if (!this.lanes.includes(r)) b.drawImage(world.blocked, 0, floorY(r) - 78, W, 78)
    for (let r = 0; r < 4; r++) b.drawImage(world.shelf, 0, floorY(r), W, 12)
    this.bg = bg
    const [edge, e] = this.layer(62, H)
    e.drawImage(world.edge, 0, 0, 62, H)
    this.edge = edge
    const [dark, dc] = this.layer(W, H)
    dc.setTransform(1, 0, 0, 1, 0, 0)
    this.dark = dark
    this.darkCtx = dc
    const [hole, h] = this.layer(LIGHT_R * 2, LIGHT_R * 2)
    const g = h.createRadialGradient(LIGHT_R, LIGHT_R, 6, LIGHT_R, LIGHT_R, LIGHT_R)
    g.addColorStop(0, 'rgba(0,0,0,1)')
    g.addColorStop(0.55, 'rgba(0,0,0,0.85)')
    g.addColorStop(1, 'rgba(0,0,0,0)')
    h.fillStyle = g
    h.fillRect(0, 0, LIGHT_R * 2, LIGHT_R * 2)
    this.hole = hole
    const [door, dd] = this.layer(W + 10, H + 16)
    dd.drawImage(this.A.door, 0, 0, W + 10, H + 16)
    this.door = door
    const [beam, bb] = this.layer(W, H)
    bb.drawImage(this.A.beam, 0, 0, W, H)
    this.beam = beam
  }

  // ---------- sprites ----------

  private spr(a: Atlas, e: SpriteEntry, x: number, y: number, s: number): void {
    const q = s / a.scale
    this.ctx.drawImage(a.img, e[0], e[1], e[2], e[3], x - e[4] * q, y - e[5] * q, e[2] * q, e[3] * q)
  }

  private food(id: string): FoodSprites {
    let f = this.foodCache.get(id)
    if (!f) {
      const s = this.A.foods.sprites
      const g = (k: string): SpriteEntry | undefined => s[`${id}/${k}`]
      f = { idle: g('idle') ?? s['yogurt/idle'], idle2: g('idle-2'), act: g('act'), dmg1: g('dmg-1'), dmg2: g('dmg-2'), swell: g('swell') }
      this.foodCache.set(id, f)
    }
    return f
  }

  private foe(id: string): FoeSprites {
    let f = this.foeCache.get(id)
    if (!f) {
      const s = this.A.foes.sprites
      const frames = (p: string): FoeFrames | undefined => (s[`${id}/${p}walk-1`]
        ? { walk: [s[`${id}/${p}walk-1`], s[`${id}/${p}walk-2`] ?? s[`${id}/${p}walk-1`]], bite: [s[`${id}/${p}bite-1`] ?? s[`${id}/${p}walk-1`], s[`${id}/${p}bite-2`] ?? s[`${id}/${p}walk-2`] ?? s[`${id}/${p}walk-1`]] }
        : undefined)
      const stages = s[`${id}/s1-walk-1`] ? [frames('s1-')!, frames('s2-') ?? frames('s1-')!, frames('s3-') ?? frames('s1-')!] : undefined
      f = { base: frames('') ?? stages?.[0] ?? frames('')!, bare: frames('bare-'), open: s[`${id}/open`], stages }
      if (!f.base) f.base = { walk: [s['mold/walk-1'], s['mold/walk-2']], bite: [s['mold/bite-1'], s['mold/bite-2']] }
      this.foeCache.set(id, f)
    }
    return f
  }

  // ---------- σχέδιο ----------

  draw(S: Session, o: DrawOptions): void {
    const c = this.ctx
    const B = S.B
    const t = S.time
    const calm = S.calm
    if (!this.bg) return
    c.setTransform(this.k, 0, 0, this.k, 0, 0)
    c.globalAlpha = 1
    c.globalCompositeOperation = 'source-over'
    if (S.shake > 0 && !calm) { const sh = S.shake * 4; c.translate(Math.sin(t * 70) * sh, Math.cos(t * 83) * sh) }
    c.drawImage(this.bg, 0, 0, W, H)

    this.zones(S)
    const run = S.phase === 'run'
    if (run && S.sel && S.sel !== 'tap') this.slots(S)
    if (S.cursorOn && run) {
      c.setLineDash(NO_DASH)
      c.strokeStyle = '#7FC8FF'
      c.lineWidth = 3.5
      c.beginPath()
      c.roundRect(cx(S.cursor.c) - 28, floorY(S.cursor.r) - 82, 56, 80, 10)
      c.stroke()
    }

    // σκιές
    c.fillStyle = 'rgba(5,9,24,.30)'
    for (const u of B.units) if (!u.gone) this.shadow(u.x, floorY(u.r), 22)
    const fade = S.phase === 'over' && B.state === 'win' ? Math.max(0, 1 - S.end * 1.6) : 1
    if (fade > 0.02) for (const e of B.foes) if (e.hp > 0 && !e.gone && e.def.id !== 'smell' && e.def.id !== 'fly' && e.def.id !== 'moth' && e.def.id !== 'draft') this.shadow(e.x, floorY(e.r), e.boss ? 34 : 19)

    for (const u of B.units) if (!u.gone) this.unit(S, u)
    if (fade > 0.02) for (const e of B.foes) if (e.hp > 0 && !e.gone) this.enemy(S, e, fade)
    this.shots(S)
    c.globalAlpha = 1
    c.drawImage(this.edge!, W - 62, 0, 62, H)
    if (o.showTap) this.tap(S)
    this.cubes(S)
    this.particles(S)
    this.ghost(S)
    if (B.dark) this.darkness(S, o.showTap)
    if (B.state === 'lose') { c.fillStyle = `rgba(70,95,30,${Math.min(0.55, S.end * 0.5)})`; c.fillRect(-8, -8, W + 16, H + 16) }
    this.doors(S)
  }

  private shadow(x: number, y: number, w: number): void {
    const c = this.ctx
    c.beginPath()
    c.ellipse(x, y + 1, w, 4, 0, 0, 6.2832)
    c.fill()
  }

  private zones(S: Session): void {
    const B = S.B
    if (!B.zones.length) return
    const c = this.ctx
    const fx = this.A.fx
    for (const z of B.zones) {
      const y = floorY(z.r)
      const left = Math.min(1, (z.until - B.t) / 1.2)
      c.globalAlpha = Math.max(0, left)
      if (z.kind === 'wet') this.spr(fx, fx.sprites.wet, (z.x0 + z.x1) / 2, y - 2, 1)
      else if (z.kind === 'peel') this.spr(fx, fx.sprites['banana-peel'], (z.x0 + z.x1) / 2, y - 10, 0.8)
      else {
        c.fillStyle = 'rgba(150,215,120,.35)'
        c.fillRect(Math.max(0, z.x0), y - 5, Math.min(W, z.x1) - Math.max(0, z.x0), 6)
        for (let x = X0 + 20; x < W - 20; x += 62) this.spr(fx, fx.sprites.pea, x + ((z.id * 13) % 20), y - 5, 0.6)
      }
    }
    c.globalAlpha = 1
  }

  private slots(S: Session): void {
    const c = this.ctx
    const B = S.B
    c.setLineDash(DASH)
    c.strokeStyle = '#FFB08F'
    c.lineWidth = 2.5
    c.globalAlpha = S.calm ? 0.6 : 0.5 + Math.sin(S.time * 6) * 0.15
    for (const r of B.lanes) for (let i = 0; i < COLS; i++) {
      if (unitAt(B, i, r)) continue
      c.beginPath()
      c.roundRect(cx(i) - 26, floorY(r) - 78, 52, 74, 10)
      c.fillStyle = 'rgba(255,255,255,.08)'
      c.fill()
      c.stroke()
    }
    c.setLineDash(NO_DASH)
    c.globalAlpha = 1
  }

  private unit(S: Session, u: Unit): void {
    const c = this.ctx
    const B = S.B
    const t = S.time
    const sp = this.food(u.card.id)
    const x = u.x
    const y = floorY(u.r)
    const b = B.t - u.born
    const sq = b < 0.35 && u.card.id !== 'pomegranate' && !S.calm ? Math.sin(b * 18) * (0.35 - b) * 0.9 : 0
    const br = S.calm ? 0 : Math.sin(t * 2.6 + u.id) * 0.018
    const hit = !S.calm && B.t - u.hit < 0.12 ? Math.sin(t * 60) * 1.6 : 0
    const acting = B.t - u.act < 0.2
    const recoil = acting && !S.calm ? -2.5 * (1 - (B.t - u.act) / 0.2) : 0
    let e: SpriteEntry = sp.idle
    if (u.card.id === 'pomegranate') { if (sp.swell && b > num(u.card, 'fuse_s', 0.9) * 0.45) e = sp.swell }
    else if (u.card.role === 'wall' && sp.dmg1) { const q = u.hp / u.mx; e = q < 0.34 ? sp.dmg2 ?? sp.dmg1 : q < 0.67 ? sp.dmg1 : sp.idle }
    if (acting && sp.act) e = sp.act
    else if (e === sp.idle && sp.idle2 && !S.calm && Math.floor(t * 1.6 + u.id * 0.37) % 2 === 1) e = sp.idle2
    // Κρεμμύδι: ατμός μπροστά του, όπως στο demo
    if (u.card.id === 'onion' && !u.frozen && !S.calm) {
      const far = CW * num(u.card, 'range_cells', 1.9)
      const fume = this.A.fx.sprites.fume
      for (let i = 0; i < 3; i++) {
        const q = (t * 0.5 + i / 3) % 1
        c.globalAlpha = (1 - q) * 0.55
        this.spr(this.A.fx, fume, x + 16 + q * (far - 30), y - 40 + Math.sin(t * 3 + i) * 4, 0.8)
      }
      c.globalAlpha = 1
    }
    c.save()
    c.translate(x + hit + recoil, y)
    c.scale(1 + sq - br, 1 - sq + br)
    this.spr(this.A.foods, e, 0, 0, FOOD_S)
    c.restore()
    if (u.frozen > 0) {
      const fx = this.A.fx.sprites
      const ice = u.frozen >= 3 ? fx['ice-block'] : fx['ice-block/1'] ?? fx['ice-block']
      c.globalAlpha = 0.9
      this.spr(this.A.fx, ice, x, y - 30, 1.15)
      c.globalAlpha = 1
    }
  }

  private enemy(S: Session, e: Foe, fade: number): void {
    const c = this.ctx
    const B = S.B
    const t = S.time
    const sp = this.foe(e.def.id)
    const y = floorY(e.r) + shiftY(B, e, S.calm)
    let frames = sp.base
    if (sp.stages) frames = sp.stages[Math.max(0, Math.min(2, e.stage - 1))]
    else if (sp.bare && !armored(e)) frames = sp.bare
    const statue = doorOpen(B)
    const stunned = e.stunUntil > B.t
    const still = statue || stunned
    let spr: SpriteEntry
    if (e.eat) spr = frames.bite[still ? 0 : Math.floor(t * 6 + e.id) & 1]
    else spr = frames.walk[still ? 0 : Math.floor(t * 4 + e.id) & 1]
    const openAt = sp.open ? S.opened.get(e.id) : undefined
    if (sp.open && openAt !== undefined && S.time - openAt < 0.6) spr = sp.open
    const hit = !S.calm && B.t - e.hit < 0.1 ? 0.12 : 0
    const hop = e.hop > 0 ? Math.sin((1 - e.hop) * 3.14) * 34 : 0
    const tilt = S.calm || e.eat || still ? 0 : Math.sin(t * (e.boss ? 3 : 7) + e.id) * 0.05
    c.save()
    c.translate(e.x, y - hop)
    if (tilt) c.rotate(tilt)
    c.scale((1 + hit) * fade, (1 - hit) * fade)
    this.spr(this.A.foes, spr, 0, 0, 1)
    c.restore()
    if (stunned && !S.calm) {
      const star = this.A.fx.sprites.star
      for (let i = 0; i < 2; i++) { const a = t * 5 + i * 3.14; this.spr(this.A.fx, star, e.x + Math.cos(a) * 14, y - (e.boss ? 92 : 58) + Math.sin(a) * 4, 0.5) }
    }
    if (e.boss && fade === 1) {
      c.fillStyle = INK
      c.beginPath(); c.roundRect(e.x - 32, y - 104, 64, 9, 4.5); c.fill()
      c.fillStyle = ORANGE
      c.beginPath(); c.roundRect(e.x - 30, y - 102, 60 * Math.max(0.05, e.hp / e.mx), 5, 2.5); c.fill()
    }
    if (S.sel === 'tap') {
      c.setLineDash(DASH_TAP)
      c.beginPath()
      c.arc(e.x, y - 27, (e.boss ? 44 : 30) + (S.calm ? 0 : Math.sin(t * 8) * 2), 0, 6.2832)
      c.strokeStyle = ORANGE
      c.lineWidth = 3.5
      c.stroke()
      c.setLineDash(NO_DASH)
    }
  }

  private shots(S: Session): void {
    const B = S.B
    const c = this.ctx
    const fx = this.A.fx
    for (const s of B.shots) {
      if (s.dead) continue
      if (s.kind === 'watermelon') {
        const e = this.A.foods.sprites['watermelon/idle']
        const hh = e[3] / this.A.foods.scale / 2
        c.save()
        c.translate(s.x, floorY(s.r) - hh)
        if (!S.calm) c.rotate(s.x / 24)
        this.spr(this.A.foods, e, 0, hh, 1)
        c.restore()
        continue
      }
      const e = fx.sprites[s.kind] ?? fx.sprites.chickpea
      const spin = s.kind === 'drumstick' || s.kind === 'mandarin-slice' || s.kind === 'olive-pit'
      if (!spin && !s.back) { this.spr(fx, e, s.x, s.y, 0.9); continue }
      c.save()
      c.translate(s.x, s.y)
      if (s.back) c.scale(-1, 1)
      if (spin && !S.calm) c.rotate(s.x / 14)
      this.spr(fx, e, 0, 0, 0.9)
      c.restore()
    }
  }

  private tap(S: Session): void {
    const c = this.ctx
    const B = S.B
    const t = S.time
    const fx = this.A.fx.sprites
    const home = floorY(B.lanes[B.lanes.length - 1])
    let tx = TAP_X
    let ty = home
    let face = fx['tap/idle']
    const J = S.jump
    if (J) {
      const q = J.t
      if (q < 0.18) { const z = q / 0.18; tx = TAP_X + (J.x - TAP_X) * z; ty = home + (J.y - home) * z - Math.sin(z * 3.14) * 40; face = fx['tap/catch'] }
      else if (q < 0.62) { tx = J.x + (S.calm ? 0 : Math.sin(q * 70) * 2); ty = J.y; face = Math.floor(q * 10) % 2 ? fx['tap/chew-1'] : fx['tap/chew-2'] }
      else { const z = (q - 0.62) / 0.28; tx = J.x + (TAP_X - J.x) * z; ty = J.y + (home - J.y) * z - Math.sin(Math.min(1, z) * 3.14) * 30; face = fx['tap/happy'] }
      tx = Math.max(TAP_X, tx)
    } else if (S.sel === 'tap' || (tapReady(B) && S.phase === 'run' && B.foes.some((f) => f.hp > 0 && f.x < cx(0) + 10))) face = fx['tap/ready']
    if (B.state === 'lose') face = fx['tap/dizzy']
    else if (B.state === 'win') face = fx['tap/happy']
    c.fillStyle = 'rgba(5,9,24,.30)'
    this.shadow(tx, ty, 20)
    this.spr(this.A.fx, face, tx, ty - (S.calm ? 0 : Math.abs(Math.sin(t * 2)) * 1.5), 1)
  }

  private cubes(S: Session): void {
    const c = this.ctx
    const t = S.time
    const e = this.A.fx.sprites['ice-cube']
    for (const q of S.B.cubes) {
      if (q.got) continue
      const blink = q.t > 11 && !S.calm ? 0.4 + Math.abs(Math.sin(t * 9)) * 0.6 : q.t > 11 ? 0.6 : 1
      c.globalAlpha = blink
      c.fillStyle = 'rgba(169,225,255,.28)'
      c.beginPath()
      c.arc(q.x, q.y, 20 + (S.calm ? 0 : Math.sin(t * 4) * 2), 0, 6.2832)
      c.fill()
      c.save()
      c.translate(q.x, q.y)
      if (!S.calm) c.rotate(Math.sin(t * 2 + q.id) * 0.25)
      this.spr(this.A.fx, e, 0, 0, 0.85)
      c.restore()
    }
    c.globalAlpha = 1
  }

  private particles(S: Session): void {
    const c = this.ctx
    const fx = this.A.fx
    for (const p of S.fx.pool) {
      if (!p.on) continue
      const q = p.t / p.d
      c.globalAlpha = 1 - q
      if (p.kind === PKind.Dot) {
        c.fillStyle = p.color
        c.beginPath()
        c.arc(p.x, p.y, p.r, 0, 6.2832)
        c.fill()
      } else if (p.kind === PKind.Ring) {
        c.beginPath()
        c.arc(p.x, p.y, p.r * (0.3 + 0.7 * q), 0, 6.2832)
        c.strokeStyle = p.color
        c.lineWidth = 9 * (1 - q) + 1
        c.stroke()
      } else {
        const e = fx.sprites[p.sprite]
        if (!e) continue
        const x = p.kind === PKind.Beam ? p.x + (p.tx - p.x) * q : p.x
        const y = p.kind === PKind.Beam ? p.y + (p.ty - p.y) * q : p.y
        if (p.rot) { c.save(); c.translate(x, y); c.rotate(p.rot); this.spr(fx, e, 0, 0, p.r); c.restore() }
        else this.spr(fx, e, x, y, p.r)
      }
    }
    c.globalAlpha = 1
  }

  private ghost(S: Session): void {
    const hv = S.hover
    if (S.phase !== 'run' || !S.sel || S.sel === 'tap' || !hv) return
    const i = Math.floor((hv.x - X0) / CW)
    const r = Math.floor((hv.y - 44) / 100)
    if (i < 0 || i >= COLS || !S.B.lanes.includes(r) || unitAt(S.B, i, r)) return
    const c = this.ctx
    c.globalAlpha = 0.6
    this.spr(this.A.foods, this.food(S.sel).idle, cx(i), floorY(r), FOOD_S)
    c.globalAlpha = 1
  }

  /** Σκοτάδι: φως 70 px γύρω από φαγητά, βλήματα, παγάκια (και τον Ταπ). Τα μάτια των εχθρών φαίνονται αχνά. */
  private darkness(S: Session, showTap: boolean): void {
    const d = this.darkCtx!
    const dark = this.dark!
    const hole = this.hole!
    const B = S.B
    const k = this.k
    d.globalCompositeOperation = 'source-over'
    d.clearRect(0, 0, dark.width, dark.height)
    d.fillStyle = 'rgba(5,9,24,0.93)'
    d.fillRect(0, 0, dark.width, dark.height)
    d.globalCompositeOperation = 'destination-out'
    const R = LIGHT_R * k
    for (const u of B.units) if (!u.gone && glows(B, u)) d.drawImage(hole, u.x * k - R, (floorY(u.r) - 30) * k - R, R * 2, R * 2)
    for (const s of B.shots) if (!s.dead) d.drawImage(hole, s.x * k - R, s.y * k - R, R * 2, R * 2)
    for (const q of B.cubes) if (!q.got) d.drawImage(hole, q.x * k - R, q.y * k - R, R * 2, R * 2)
    if (showTap) d.drawImage(hole, TAP_X * k - R, (floorY(B.lanes[B.lanes.length - 1]) - 30) * k - R, R * 2, R * 2)
    d.globalCompositeOperation = 'source-over'
    const c = this.ctx
    c.drawImage(dark, 0, 0, W, H)
    c.fillStyle = 'rgba(255,247,214,.55)'
    for (const e of B.foes) {
      if (e.hp <= 0 || e.gone) continue
      const y = floorY(e.r) + shiftY(B, e, S.calm) - (e.boss ? 62 : e.def.id === 'cockroach' ? 22 : 38)
      const x = e.x - (e.def.id === 'cockroach' ? 12 : 0)      // η Κατσαρίδα έχει το κεφάλι μπροστά
      c.beginPath(); c.arc(x - 6, y, 2.4, 0, 6.2832); c.arc(x + 5, y, 2.4, 0, 6.2832); c.fill()
    }
  }

  private doors(S: Session): void {
    const c = this.ctx
    const calm = S.calm
    // Κανόνας «ανοίγει η πόρτα»: προειδοποίηση (λαμπάκι), φως όσο είναι ανοιχτή, χτύπημα όταν κλείνει.
    if (S.doorRule === 'warn') {
      c.globalAlpha = calm ? 0.8 : 0.4 + Math.abs(Math.sin(S.doorRuleT * 10)) * 0.6
      c.fillStyle = ORANGE
      c.beginPath(); c.roundRect(160, 4, 70, 18, 8); c.fill()
      c.globalAlpha = 1
    }
    if (S.doorRule === 'open' && doorOpen(S.B)) {
      c.globalAlpha = calm ? 0.8 : Math.min(0.85, S.doorRuleT * 4)
      c.drawImage(this.beam!, 0, 0, W, H)
      c.globalAlpha = 1
    }
    if (S.doorRule === 'slam') this.slab(S.doorRuleT / 0.38, calm)
    // Αρχή: η πόρτα κλείνει, το φως σβήνει. Νίκη: το φως ξαναγυρίζει.
    if (S.phase === 'ready' || S.phase === 'door' || (S.phase === 'over' && S.B.state === 'win')) {
      if (S.light > 0.02) { c.globalAlpha = S.light * 0.85; c.drawImage(this.beam!, 0, 0, W, H); c.globalAlpha = 1 }
    }
    if (S.phase === 'door') this.slab(S.door, calm)
  }

  /** Η πόρτα γλιστράει από δεξιά (p 0→1) και μετά σβήνει (p 1→1,9). Με μείωση κίνησης: κόβει, χωρίς γλίστρημα. */
  private slab(p: number, calm: boolean): void {
    const c = this.ctx
    const slide = calm ? 1 : Math.min(1, p)
    const a = p > 1 ? Math.max(0, 1 - (p - 1) / 0.9) : 1
    if (a <= 0) return
    c.globalAlpha = a
    const w = W * slide * slide
    c.drawImage(this.door!, W - w - 5, -8, W + 10, H + 16)
    c.globalAlpha = 1
  }
}
