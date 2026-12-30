// Σωματίδια με σταθερή δεξαμενή (pool): κανένα νέο αντικείμενο ανά καρέ. Όταν γεμίσει, το παλαιότερο ξαναχρησιμοποιείται.
// Καθαρή TypeScript (χωρίς DOM), ώστε να ελέγχεται σε tests. Τα σχεδιάζει το render/renderer.ts.

export const PKind = { Dot: 0, Ring: 1, Sprite: 2, Beam: 3 } as const
export type PKind = (typeof PKind)[keyof typeof PKind]

export interface Particle {
  on: boolean
  kind: PKind
  x: number; y: number; vx: number; vy: number; g: number
  t: number; d: number; r: number
  color: string
  sprite: string        // κλειδί του fx atlas (Sprite / Beam)
  rot: number; vr: number
  tx: number; ty: number // στόχος (Beam: από x,y προς tx,ty)
}

const blank = (): Particle => ({ on: false, kind: PKind.Dot, x: 0, y: 0, vx: 0, vy: 0, g: 0, t: 0, d: 1, r: 1, color: '#fff', sprite: '', rot: 0, vr: 0, tx: 0, ty: 0 })

export class Particles {
  readonly pool: Particle[]
  private next = 0
  /** Μείωση κίνησης: μόνο τα απαραίτητα (δακτύλιος έκρηξης, ακτίνες ελέγχου) μένουν, χωρίς σκόνη. */
  calm = false

  constructor(size = 320) {
    this.pool = Array.from({ length: size }, blank)
  }

  private take(): Particle {
    const p = this.pool[this.next]
    this.next = (this.next + 1) % this.pool.length
    p.on = true; p.t = 0; p.vx = 0; p.vy = 0; p.g = 0; p.rot = 0; p.vr = 0; p.sprite = ''
    return p
  }

  /** Σκόνη: n κουκκίδες σε τυχαίες κατευθύνσεις (ταχύτητα v), όπως το puff() του demo. */
  puff(x: number, y: number, colors: readonly string[], n: number, v: number, rnd: () => number): void {
    if (this.calm) return
    for (let i = 0; i < n; i++) {
      const p = this.take()
      const a = rnd() * 6.2832
      const s = v * (0.4 + rnd())
      p.kind = PKind.Dot; p.x = x; p.y = y; p.vx = Math.cos(a) * s; p.vy = Math.sin(a) * s - v * 0.4; p.g = 260
      p.d = 0.35 + rnd() * 0.3; p.color = colors[i % colors.length]; p.r = 2.5 + rnd() * 3
    }
  }

  sprites(x: number, y: number, sprite: string, n: number, v: number, rnd: () => number, d = 0.6): void {
    if (this.calm) return
    for (let i = 0; i < n; i++) {
      const p = this.take()
      const a = rnd() * 6.2832
      const s = v * (0.4 + rnd())
      p.kind = PKind.Sprite; p.sprite = sprite; p.x = x; p.y = y; p.vx = Math.cos(a) * s; p.vy = Math.sin(a) * s - v * 0.5; p.g = 300
      p.d = d * (0.7 + rnd() * 0.5); p.r = 0.55 + rnd() * 0.3; p.rot = rnd() * 6.28; p.vr = (rnd() - 0.5) * 8
    }
  }

  /** Ένα sprite που μένει στη θέση του λίγο (π.χ. συννεφάκι τοποθέτησης). */
  stamp(x: number, y: number, sprite: string, d: number, scale = 1): void {
    if (this.calm) return
    const p = this.take()
    p.kind = PKind.Sprite; p.sprite = sprite; p.x = x; p.y = y; p.d = d; p.r = scale
  }

  ring(x: number, y: number, r: number, d: number, color: string): void {
    const p = this.take()
    p.kind = PKind.Ring; p.x = x; p.y = y; p.r = r; p.d = d; p.color = color
  }

  /** Ακτίνα από (x,y) προς (tx,ty): το sprite ταξιδεύει (λάσο, φωνή, αρακάς). Μένει και με μείωση κίνησης: δείχνει τι έγινε. */
  beam(x: number, y: number, tx: number, ty: number, sprite: string, d: number): void {
    const p = this.take()
    p.kind = PKind.Beam; p.sprite = sprite; p.x = x; p.y = y; p.tx = tx; p.ty = ty; p.d = d; p.r = 1
  }

  step(dt: number): void {
    for (const p of this.pool) {
      if (!p.on) continue
      p.t += dt
      if (p.t >= p.d) { p.on = false; continue }
      p.x += p.vx * dt
      p.y += p.vy * dt
      p.vy += p.g * dt
      p.rot += p.vr * dt
    }
  }

  clear(): void { for (const p of this.pool) p.on = false }

  get active(): number {
    let n = 0
    for (const p of this.pool) if (p.on) n++
    return n
  }
}
