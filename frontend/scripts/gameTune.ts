// Ρύθμιση δυσκολίας του Fridge Fight με το μέτριο bot (npm run game:tune -- <εντολή>).
//
//   measure   [--n 80]                   νίκες ανά πίστα: τράπουλα του «αναμενόμενου παιδιού», σταθερά seeds
//   levels    [--n 120] [--write]        πολύ εύκολη: ανεβάζει το foe_hp_multiplier· πολύ δύσκολη: το κατεβάζει ως το 1,
//                                        και αν δε φτάνει αραιώνει τα κύματα (στόχοι: band() στο src/game/bot.ts)
//   slots     [--n 60] [--cold]          κάθε κάρτα στην ίδια θέση της τράπουλας (πυρήνας του demo + η κάρτα)
//   tunecards --cards a,b --goal 0.7     δυαδική αναζήτηση του «διακόπτη» κάθε κάρτας ως τη διάμεσο
//   cards                                κάθε κάρτα που έχει το παιδί σε κάθε πίστα (αργό, για διάγνωση)
//   --levels 3,7 | --from N --to M       ποιες πίστες· --jobs K παράλληλες διεργασίες (προεπιλογή 6)
//
// Η μέτρηση γράφεται στο docs/game/tuning/measure_n<N>.json. Μόνο το `levels --write` αλλάζει το
// src/game/data/levels.json· οι κάρτες αλλάζουν με το χέρι. Μόνο node και vite-node (ήδη εγκατεστημένο με το vitest).
import { spawn } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { band, BOTS, botDeck, ownedAt, winRate } from '../src/game/bot'
import { CARDS, card } from '../src/game/cards'
import { foe as foeDef } from '../src/game/foes'
import { deckSize, LEVELS } from '../src/game/levels'
import type { CardDef, LevelDef } from '../src/game/types'

const HERE = dirname(fileURLToPath(import.meta.url))
const LEVELS_JSON = resolve(HERE, '../src/game/data/levels.json')
const OUT = resolve(HERE, '../../docs/game/tuning')

const args = process.argv.slice(2)
const cmd = args[0] ?? 'measure'
const opt = (k: string, d: number): number => { const i = args.indexOf(`--${k}`); return i >= 0 ? Number(args[i + 1]) : d }
const flag = (k: string): boolean => args.includes(`--${k}`)
const N = opt('n', cmd === 'levels' ? 120 : 80)
const FROM = opt('from', 1)
const TO = opt('to', 84)
const JOBS = opt('jobs', 6)
const CHILD = flag('child')

const target = (n: number): number => { const [lo, hi] = band(n); return hi === 1 ? 0.98 : (lo + hi) / 2 }

const deckFor = (L: LevelDef, force?: string) => botDeck(ownedAt(L.level), deckSize(L), force)
const withHp = (L: LevelDef, m: number): LevelDef => ({ ...L, foe_hp_multiplier: m })

function measureOne(L: LevelDef, n: number): number {
  return winRate(L, deckFor(L), n, BOTS.medium, 1000 + L.level)
}

/** Ομοιόμορφη αραίωση των κυμάτων: κρατά περίπου το f, πάντα τα αφεντικά και πάντα τον τελευταίο. */
export function thin(waves: LevelDef['waves'], f: number): LevelDef['waves'] {
  if (f >= 0.999) return waves
  const out = waves.filter((_, i) => i === waves.length - 1 || foeDef(waves[i][1]).role === 'boss' || Math.floor((i + 1) * f) > Math.floor(i * f))
  return out
}

type TuneRow = { level: number; before: number; after: number; m0: number; m: number; keep: number; waves0: number; waves: number; ok: boolean }

/** Πολύ εύκολη: ανεβάζει το hp. Πολύ δύσκολη: πρώτα κατεβάζει το hp ως το 1 (τα κύματα μένουν γεμάτα), και αν δε φτάνει, τα αραιώνει. */
function tuneOne(L: LevelDef): TuneRow {
  const before = measureOne(L, N)
  const [lo, hi] = band(L.level)
  const row = (after: number, m: number, keep: number, ok: boolean): TuneRow =>
    ({ level: L.level, before, after, m0: L.foe_hp_multiplier, m, keep, waves0: L.waves.length, waves: thin(L.waves, keep).length, ok })
  if (before >= lo && before <= hi) return row(before, L.foe_hp_multiplier, 1, true)
  const goal = target(L.level)
  const at = (m: number, keep: number, n = N): number => measureOne({ ...L, foe_hp_multiplier: m, waves: thin(L.waves, keep) }, n)
  let best = { m: L.foe_hp_multiplier, keep: 1, r: before }
  const consider = (m: number, keep: number, r: number): void => { if (Math.abs(r - goal) < Math.abs(best.r - goal)) best = { m, keep, r } }
  const bisect = (lo0: number, hi0: number, run: (k: number) => number, steps: number): number => {
    let a = lo0, b = hi0                                       // run(k) αυξάνεται με το k (πιο εύκολο)
    let k = (a + b) / 2
    for (let i = 0; i < steps; i++) {
      k = (a + b) / 2
      const r = run(k)
      if (Math.abs(r - goal) < 0.03) break                     // αρκετά κοντά: το after μετριέται ξανά με διπλάσιο n
      if (r > goal) b = k; else a = k
    }
    return k
  }
  if (before > hi) {
    // πιο δύσκολο: k = -log(συντελεστή hp), από 1× ως 4×
    bisect(-Math.log(4), 0, (k) => { const m = +(L.foe_hp_multiplier * Math.exp(-k)).toFixed(3); const r = at(m, 1); consider(m, 1, r); return r }, 8)
  } else {
    // πιο εύκολο: hp από το σημερινό ως το 1 (το 1 πρώτα: αν ούτε αυτό φτάνει, δεν έχει νόημα η αναζήτηση)
    const m1 = Math.min(1, L.foe_hp_multiplier)
    const floor = at(m1, 1)
    consider(m1, 1, floor)
    if (floor >= lo) {
      bisect(0, Math.log(L.foe_hp_multiplier / m1), (k) => { const m = +(L.foe_hp_multiplier * Math.exp(-k)).toFixed(3); const r = at(m, 1); consider(m, 1, r); return r }, 7)
    } else {
      // k = 1 − f, κρατά f από 1 ως 0,35
      bisect(0, 0.65, (k) => { const f = +(1 - k).toFixed(3); const r = at(m1, f); consider(m1, f, r); return r }, 7)
    }
  }
  const after = at(best.m, best.keep, N * 2)
  return row(after, best.m, best.keep, after >= lo - 0.03 && after <= hi + 0.03)
}

// ---------- κάρτες: ίδια θέση της τράπουλας ----------
// Σταθερός πυρήνας (κάρτες του demo) και η υποψήφια στην 4η θέση. Πίστες με νίκες του πυρήνα κοντά στο 50–70%, ώστε η
// διαφορά να φαίνεται. Οι κρύες πίστες μόνο για τη Φακές σούπα (αλλού δεν κάνει τίποτα).
const SLOT_LEVELS = [14, 22, 28, 44, 56]
const COLD_LEVELS = [26, 29, 32]
const CORE = ['yogurt', 'chickpeas', 'feta', 'onion']
const CANDIDATES = CARDS.filter((c) => !CORE.includes(c.id)).map((c) => c.id)

/** Ο «διακόπτης δύναμης» κάθε κάρτας-πρότασης για τη ρύθμιση: ποια παράμετρος κλιμακώνεται. */
const KNOB: Record<string, string[]> = {
  tomato: ['damage', 'splash_damage'], corn: ['damage'], sardines: ['damage'], pasta: ['hold_s', 'boss_slow_s'], egg: ['hp'],
  halloumi: ['hp'], broccoli: ['push_cells', 'boss_push_cells'], apple: ['damage'], orange: ['damage'], mandarin: ['damage'],
  chicken: ['damage'], 'lentil-soup': ['warm_cells'], peas: ['cooldown_s'], banana: ['slide_cells'], shrimp: ['damage'],
  strawberries: ['heal_per_s'], spinach: ['rate_multiplier'], salmon: ['cooldown_s'], souvlaki: ['damage'],
}
const ORIGINAL = new Map(CARDS.map((c) => [c.id, JSON.parse(JSON.stringify(c)) as CardDef]))

/** Κλιμάκωση της δύναμης: s > 1 πιο δυνατή. Για την επαναφόρτιση διαιρεί, για το Σπανάκι κλιμακώνει το +35%. */
function applyScale(id: string, s: number): void {
  const c = card(id) as CardDef & { params: Record<string, number> }
  const o = ORIGINAL.get(id)! as CardDef & { params: Record<string, number> }
  for (const k of KNOB[id] ?? []) {
    if (k === 'hp') c.hp = +((o.hp ?? 0) * s).toFixed(1)
    else if (k === 'cooldown_s') c.cooldown_s = +(o.cooldown_s / s).toFixed(1)
    else if (k === 'rate_multiplier') c.params[k] = +(1 + (o.params[k] - 1) * s).toFixed(3)
    else c.params[k] = +(o.params[k] * s).toFixed(3)
  }
}

function slotRate(id: string, n: number): number {
  const levels = id === 'lentil-soup' || flag('cold') ? COLD_LEVELS : SLOT_LEVELS
  let sum = 0
  for (const lv of levels) {
    const L = LEVELS[lv - 1]
    const ids = [...CORE.slice(0, 3), id, CORE[3]].slice(0, L.modifier === 'deck-4' ? 4 : L.deck_size)
    const deck = ids.map(card)
    sum += winRate(L, deck, n, BOTS.medium, 9000 + lv)
  }
  return sum / levels.length
}

/** Δυαδική αναζήτηση του συντελεστή ώστε η κάρτα να φτάσει τη διάμεσο (αφήνει περιθώριο: στόχος η διάμεσος). */
function tuneCard(id: string, goal: number): { id: string; s: number; rate: number; values: Record<string, number> } {
  let a = Math.log(0.4), b = Math.log(3)
  let best = { s: 1, rate: slotRate(id, N) }
  for (let i = 0; i < 7 && Math.abs(best.rate - goal) > 0.04; i++) {
    const k = (a + b) / 2
    applyScale(id, Math.exp(k))
    const r = slotRate(id, N)
    if (Math.abs(r - goal) < Math.abs(best.rate - goal)) best = { s: Math.exp(k), rate: r }
    if (r < goal) a = k; else b = k
  }
  applyScale(id, best.s)
  const c = card(id) as CardDef & { params: Record<string, number> }
  const values: Record<string, number> = {}
  for (const k of KNOB[id] ?? []) values[k] = k === 'hp' ? c.hp! : k === 'cooldown_s' ? c.cooldown_s : c.params[k]
  return { id, s: +best.s.toFixed(3), rate: best.rate, values }
}

function cardsOne(L: LevelDef): { level: number; rates: Record<string, number>; median: number } {
  const owned = ownedAt(L.level).filter((c) => c.role !== 'ice')
  const rates: Record<string, number> = {}
  for (const c of owned) rates[c.id] = winRate(L, deckFor(L, c.id), N, BOTS.medium, 5000 + L.level)
  const sorted = Object.values(rates).sort((x, y) => x - y)
  const median = sorted.length ? sorted[Math.floor(sorted.length / 2)] : 0
  return { level: L.level, rates, median }
}

// ---------- παράλληλα: το ίδιο script σε --child διεργασίες, μία ανά κομμάτι ----------

function runChild(ls: number[]): Promise<unknown[]> {
  return new Promise((ok, fail) => {
    const p = spawn('npx', ['vite-node', fileURLToPath(import.meta.url), '--', cmd, '--child', '--n', String(N), '--only', ls.join(',')],
      { cwd: resolve(HERE, '..') })
    let out = ''
    let err = ''
    p.stdout.on('data', (d) => { out += d })
    p.stderr.on('data', (d) => { err += d })
    p.on('close', (code) => {
      if (code !== 0) return fail(new Error(err))
      const line = out.trim().split('\n').filter((x) => x.startsWith('{')).pop() ?? '{"rows":[]}'
      ok((JSON.parse(line) as { rows: unknown[] }).rows)
    })
  })
}

function runCardChild(ids: string[], goal: number, set: string): Promise<unknown[]> {
  return new Promise((ok, fail) => {
    const a = ['vite-node', fileURLToPath(import.meta.url), '--', cmd, '--child', '--n', String(N), '--cards', ids.join(','), '--goal', String(goal)]
    if (flag('cold')) a.push('--cold')
    if (set) a.push('--set', set)
    const p = spawn('npx', a, { cwd: resolve(HERE, '..') })
    let out = ''
    let err = ''
    p.stdout.on('data', (d) => { out += d })
    p.stderr.on('data', (d) => { err += d })
    p.on('close', (code) => {
      if (code !== 0) return fail(new Error(err))
      ok((JSON.parse(out.trim().split('\n').filter((x) => x.startsWith('{')).pop()!) as { rows: unknown[] }).rows)
    })
  })
}

async function runCardChildren(ids: string[], goal: number, set: string): Promise<unknown[]> {
  const chunks: string[][] = Array.from({ length: Math.min(JOBS, ids.length) }, () => [])
  ids.forEach((id, i) => chunks[i % chunks.length].push(id))
  return (await Promise.all(chunks.map((c) => runCardChild(c, goal, set)))).flat()
}

async function runChildren(levels: number[]): Promise<unknown[]> {
  const chunks: number[][] = Array.from({ length: Math.min(JOBS, levels.length) }, () => [])
  levels.forEach((l, i) => chunks[i % chunks.length].push(l))
  return (await Promise.all(chunks.map(runChild))).flat()
}

/** Ίδια μορφή με το αρχείο: μία πίστα ανά γραμμή, ώστε το diff να δείχνει μόνο τις αλλαγμένες. */
export function levelsJson(file: { levels: LevelDef[] } & Record<string, unknown>): string {
  const head = Object.entries(file).filter(([k]) => k !== 'levels').map(([k, v]) => ` ${JSON.stringify(k)}:${JSON.stringify(v)}`)
  return `{\n${head.join(',\n')},\n "levels":[\n${file.levels.map((l) => `  ${JSON.stringify(l)}`).join(',\n')}\n ]\n}\n`
}

async function main(): Promise<void> {
  const onlyArg = args.indexOf('--only')
  const pickArg = args.indexOf('--levels')
  const levels = onlyArg >= 0 ? args[onlyArg + 1].split(',').map(Number)
    : pickArg >= 0 ? args[pickArg + 1].split(',').map(Number)
      : LEVELS.filter((l) => l.level >= FROM && l.level <= TO).map((l) => l.level)
  if (cmd === 'slots' || cmd === 'tunecards') {
    const cardArg = args.indexOf('--cards')
    const ids = cardArg >= 0 ? args[cardArg + 1].split(',') : CANDIDATES
    const goal = opt('goal', 0)
    const set = args.indexOf('--set')
    if (set >= 0) for (const kv of args[set + 1].split(';')) { const [id, sc] = kv.split('='); if (id) applyScale(id, Number(sc)) }
    if (CHILD) {
      const rows = ids.map((id) => (cmd === 'slots' ? { id, rate: slotRate(id, N) } : tuneCard(id, goal)))
      process.stdout.write(JSON.stringify({ rows }) + '\n')
      return
    }
    const rows = await runCardChildren(ids, goal, set >= 0 ? args[set + 1] : '')
    for (const r of rows) console.log(JSON.stringify(r))
    return
  }
  const work = (n: number): unknown => {
    const L = LEVELS[n - 1]
    if (cmd === 'levels') return tuneOne(L)
    if (cmd === 'cards') return cardsOne(L)
    return { level: n, rate: measureOne(L, N), band: band(n), deck: deckFor(L).map((c) => c.id) }
  }
  if (CHILD) {
    // Με αυτή τη σειρά η πιο αργή πίστα δεν μένει τελευταία.
    process.stdout.write(JSON.stringify({ rows: levels.map(work) }) + '\n')
    return
  }
  const rows = (JOBS > 1 ? await runChildren(levels) : levels.map(work)) as { level: number }[]
  rows.sort((a, b) => a.level - b.level)
  if (cmd === 'measure') {                                  // μόνο η μέτρηση μένει ως αναφορά· τα υπόλοιπα στην έξοδο
    mkdirSync(OUT, { recursive: true })
    writeFileSync(resolve(OUT, `measure_n${N}.json`), JSON.stringify(rows, null, 1))
  }
  for (const r of rows) console.log(JSON.stringify(r))
  if (cmd === 'levels' && flag('write')) {
    const file = JSON.parse(readFileSync(LEVELS_JSON, 'utf-8')) as { levels: LevelDef[] }
    for (const r of rows as unknown as TuneRow[]) {
      const L = file.levels[r.level - 1]
      L.foe_hp_multiplier = r.m
      L.waves = thin(L.waves, r.keep)
      L.bot_win_rate_draft = +r.after.toFixed(2)
    }
    writeFileSync(LEVELS_JSON, levelsJson(file))
    console.log('levels.json written')
  }
}

void main()
