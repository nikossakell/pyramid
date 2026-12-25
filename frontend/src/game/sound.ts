// Ήχοι του Fridge Fight: WebAudio, χωρίς αρχεία (port του docs/game/reference/demo_sound.js, ίδιες συνταγές).
// Το AudioContext δημιουργείται μόνο μετά από χειρονομία του παιδιού (unlock), όπως θέλουν οι browsers. Σίγαση: την
// κρατά το stores/game (localStorage)· εδώ μόνο εφαρμόζεται. Αν το WebAudio αποτύχει, ο ήχος σβήνει σιωπηλά.

export type SoundKey =
  | 'place' | 'shot' | 'hit' | 'die' | 'ice' | 'snap' | 'save' | 'boom' | 'roll' | 'thud' | 'eaten' | 'up'
  | 'whoosh' | 'spew' | 'door' | 'win' | 'lose'

type Ctx = AudioContext
let ac: Ctx | null = null
let muted = false
let broken = false
const lastAt: Partial<Record<SoundKey, number>> = {}
/** Ελάχιστο διάστημα ανά ήχο (s): πολλές βολές στο ίδιο καρέ δεν γίνονται θόρυβος. */
const GAP: Partial<Record<SoundKey, number>> = { shot: 0.05, hit: 0.04, die: 0.05, ice: 0.04 }

export function setMuted(m: boolean): void { muted = m }
export const isMuted = (): boolean => muted

/** Από χειρονομία (pointerdown / κουμπί): δημιουργεί ή ξυπνά το AudioContext. */
export function unlock(): void {
  if (broken || muted) return
  try {
    const C = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
    if (!C) { broken = true; return }
    ac = ac ?? new C()
    if (ac.state === 'suspended') void ac.resume()
  } catch { broken = true }
}

export function suspend(): void {
  try { if (ac && ac.state === 'running') void ac.suspend() } catch { /* ignore */ }
}

function tone(c: Ctx, n: number, type: OscillatorType, a: number, b: number, d: number, v: number, w = 0): void {
  const o = c.createOscillator()
  const g = c.createGain()
  o.type = type
  o.frequency.setValueAtTime(a, n + w)
  o.frequency.exponentialRampToValueAtTime(b, n + w + d)
  g.gain.setValueAtTime(v, n + w)
  g.gain.exponentialRampToValueAtTime(0.001, n + w + d)
  o.connect(g)
  g.connect(c.destination)
  o.start(n + w)
  o.stop(n + w + d + 0.02)
}

const noiseCache = new Map<number, AudioBuffer>()
function noise(c: Ctx, d: number, v: number, f: number): void {
  const key = Math.round(d * 1000)
  let b = noiseCache.get(key)
  if (!b) {
    b = c.createBuffer(1, Math.max(1, Math.floor(c.sampleRate * d)), c.sampleRate)
    const q = b.getChannelData(0)
    for (let i = 0; i < q.length; i++) q[i] = (Math.random() * 2 - 1) * (1 - i / q.length)
    noiseCache.set(key, b)
  }
  const s = c.createBufferSource()
  const l = c.createBiquadFilter()
  const g = c.createGain()
  l.type = 'lowpass'
  l.frequency.value = f
  g.gain.value = v
  s.buffer = b
  s.connect(l)
  l.connect(g)
  g.connect(c.destination)
  s.start()
}

export function play(k: SoundKey): void {
  if (muted || broken || !ac || ac.state !== 'running') return
  try {
    const c = ac
    const n = c.currentTime
    const gap = GAP[k]
    if (gap !== undefined) { if (n - (lastAt[k] ?? -9) < gap) return; lastAt[k] = n }
    switch (k) {
      case 'place': tone(c, n, 'sine', 260, 130, 0.12, 0.2); noise(c, 0.06, 0.15, 1200); break
      case 'shot': tone(c, n, 'triangle', 420, 240, 0.07, 0.05); break
      case 'hit': tone(c, n, 'square', 170, 90, 0.05, 0.035); break
      case 'die': tone(c, n, 'sawtooth', 240, 60, 0.18, 0.07); noise(c, 0.12, 0.12, 700); break
      case 'ice': tone(c, n, 'sine', 1250, 1750, 0.09, 0.1); tone(c, n, 'sine', 1900, 2300, 0.09, 0.06, 0.05); break
      case 'snap': case 'save': noise(c, 0.07, 0.4, 2500); tone(c, n, 'square', 150, 70, 0.1, 0.12, 0.02); break
      case 'boom': noise(c, 0.4, 0.5, 500); tone(c, n, 'sine', 130, 35, 0.35, 0.3); break
      case 'roll': tone(c, n, 'sine', 70, 110, 0.9, 0.16); break
      case 'thud': case 'eaten': tone(c, n, 'sine', 150, 55, 0.14, 0.2); break
      case 'up': tone(c, n, 'triangle', 440, 440, 0.09, 0.1); tone(c, n, 'triangle', 660, 660, 0.14, 0.1, 0.09); break
      case 'whoosh': noise(c, 0.3, 0.12, 1600); break
      case 'spew': tone(c, n, 'sawtooth', 90, 200, 0.35, 0.08); break
      case 'door': noise(c, 0.18, 0.5, 260); tone(c, n, 'sine', 85, 40, 0.25, 0.35); break
      case 'win': noise(c, 0.1, 0.2, 900); [523, 659, 784].forEach((f, i) => tone(c, n, 'triangle', f, f, 0.22, 0.12, 0.15 + i * 0.12)); break
      case 'lose': tone(c, n, 'sawtooth', 220, 70, 0.7, 0.1); break
    }
  } catch { broken = true }
}
