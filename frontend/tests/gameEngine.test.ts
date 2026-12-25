// Fridge Fight: κανόνες μάχης (src/game/engine.ts). Καθαρή TS: τρέχει χωρίς DOM.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { BATTLE, CARDS, card } from '@/game/cards'
import {
  advance, BREACH_X, canPlace, createBattle, cx, DT, floorY, grab, lanesFor, LIGHT_R, lit, place, removeUnit, SPAWN_X, step,
  tapIce, tapMove, tapReady, unitAt, type Battle,
} from '@/game/engine'
import { FOES, foe } from '@/game/foes'
import { LEVELS, level } from '@/game/levels'
import { mulberry32 } from '@/game/rng'
import type { CardDef, GameEvent, LevelDef } from '@/game/types'

const deck = (ids: string[]): CardDef[] => ids.map(card)
const base = (o: Partial<LevelDef> = {}): LevelDef => ({ ...level(5), rule: null, modifier: null, waves: [], ...o })
const battle = (o: Partial<LevelDef> = {}, ids = ['yogurt', 'olives', 'feta', 'chickpeas', 'onion'], seed = 1): Battle =>
  createBattle({ level: base(o), deck: deck(ids), rng: mulberry32(seed) })
/** Τρέχει και κρατά όλα τα γεγονότα (η μηχανή τα αφήνει στον καταναλωτή να τα αδειάζει). */
function run(B: Battle, s: number): GameEvent[] {
  const all: GameEvent[] = []
  const n = Math.round(s / DT)
  for (let i = 0; i < n && B.state === 'play'; i++) { step(B); all.push(...B.events); B.events.length = 0 }
  return all
}
const kinds = (ev: GameEvent[]): Set<string> => new Set(ev.map((e) => e.k))

describe('καθαρή μηχανή', () => {
  it('χωρίς Vue, DOM, Date ή Math.random στα αρχεία της μηχανής', () => {
    for (const f of ['engine', 'rng', 'types', 'cards', 'foes', 'levels', 'economy']) {
      const src = readFileSync(resolve(__dirname, `../src/game/${f}.ts`), 'utf-8').replace(/\/\/.*$|\/\*[\s\S]*?\*\//gm, '')
      expect(src, f).not.toMatch(/Math\.random|new Date|Date\.now|from 'vue'|document\.|window\.|performance\./)
    }
  })
  it('ίδιο seed και ίδιες κινήσεις: ίδια μάχη· άλλο seed: άλλη', () => {
    const play = (seed: number): string => {
      const B = createBattle({ level: level(20), deck: deck(['yogurt', 'chickpeas', 'feta', 'tomato', 'onion']), rng: mulberry32(seed) })
      const log: string[] = []
      for (let i = 0; i < 60 * 80 && B.state === 'play'; i++) {
        step(B)
        if (i % 120 === 0) place(B, ['yogurt', 'chickpeas', 'feta'][(i / 120) % 3], (i / 120) % 5, B.lanes[(i / 120) % B.lanes.length])
        for (const c of B.cubes) if (c.t > 1) grab(B, c)
        for (const e of B.events) log.push(`${e.k}:${'x' in e ? Math.round(e.x) : ''}`)
        B.events.length = 0
      }
      return `${B.state}|${B.ice}|${B.lids}|${B.foes.length}|${log.join(',')}`
    }
    expect(play(7)).toBe(play(7))
    expect(play(7)).not.toBe(play(8))
  })
  it('ταμπλό 390×456: στήλες, πάτωμα, Ταπ, είσοδος, όριο', () => {
    expect([0, 1, 2, 3, 4].map(cx)).toEqual([93, 155, 217, 279, 341])
    expect([0, 1, 2, 3].map(floorY)).toEqual([144, 244, 344, 444])
    expect(SPAWN_X).toBe(408)
    expect(BREACH_X).toBe(44)
    expect(lanesFor(2)).toEqual([1, 2])
    expect(lanesFor(3)).toEqual([1, 2, 3])
    expect(lanesFor(4)).toEqual([0, 1, 2, 3])
  })
})

describe('τοποθέτηση, παγάκια', () => {
  it('κοστίζει παγάκια, έχει επαναφόρτιση, μία θέση ανά κουτί, μόνο σε ράφια της πίστας', () => {
    const B = battle({ shelves: 2 })
    expect(B.ice).toBe(BATTLE.start_ice)
    expect(place(B, 'olives', 0, 0)).toBeNull()                 // ράφι 0 δεν παίζει με 2 ράφια
    const u = place(B, 'olives', 0, 1)!
    expect(u).not.toBeNull()
    expect(B.ice).toBe(BATTLE.start_ice - card('olives').cost)
    expect(canPlace(B, 'olives')).toBe(false)                   // επαναφόρτιση
    expect(place(B, 'feta', 0, 1)).toBeNull()                    // πιασμένο κουτί
    expect(place(B, 'salmon', 1, 1)).toBeNull()                  // όχι στην τράπουλα
  })
  it('πίστα 1: ξεκινά με 4 και το ρολόι περιμένει το πρώτο φαγητό', () => {
    const B = createBattle({ level: level(1), deck: deck(['yogurt', 'olives', 'feta']), rng: mulberry32(1) })
    expect(B.ice).toBe(BATTLE.start_ice_level_1)
    advance(B, 10)
    expect(B.clock).toBe(0)
    expect(B.foes).toHaveLength(0)
    place(B, 'olives', 0, B.lanes[0])
    advance(B, 1)
    expect(B.clock).toBeGreaterThan(0.9)
  })
  it('πέφτουν παγάκια· το μάζεμα δίνει 1· λιώνουν αν δεν τα μαζέψεις', () => {
    const B = battle()
    const ev = run(B, 3.2)
    expect(B.cubes).toHaveLength(1)
    const before = B.ice
    expect(grab(B, B.cubes[0])).toBe(true)
    expect(B.ice).toBe(before + 1)
    expect(kinds(ev).has('ice')).toBe(false)
    run(B, BATTLE.falling_ice_every_s + BATTLE.falling_ice_lifetime_s + 1)
    expect(B.cubes.length).toBeLessThanOrEqual(3)
  })
  it('Γιαούρτι: πρώτο παγάκι στα 6 s, μετά κάθε 10 s', () => {
    const B = battle({}, ['yogurt'])
    B.dropEvery = 999; B.dropTimer = 999
    place(B, 'yogurt', 0, 1)
    run(B, 5.9)
    expect(B.cubes).toHaveLength(0)
    run(B, 0.2)
    expect(B.cubes).toHaveLength(1)
    run(B, 10)
    expect(B.cubes).toHaveLength(2)
  })
  it('κάθε φαγητό έχει πάντα τις ιδιότητες του cards.json', () => {
    for (const c of CARDS.filter((x) => x.hp !== null)) {
      const B = battle({}, [c.id])
      B.ice = 20
      const u = place(B, c.id, 2, 1)!
      run(B, 30)
      expect([u.hp, u.mx], c.id).toEqual([c.hp, c.hp])
    }
  })
  it('«Βγάλ’ το»: φεύγει χωρίς επιστροφή', () => {
    const B = battle()
    const u = place(B, 'olives', 0, 1)!
    const ice = B.ice
    expect(removeUnit(B, u)).toBe(true)
    step(B)
    expect(unitAt(B, 0, 1)).toBeUndefined()
    expect(B.ice).toBe(ice)
  })
})

describe('εχθροί, καπάκια, Ταπ, τέλος', () => {
  it('διάρρηξη χωρίς boss κοστίζει καπάκι· χωρίς καπάκια χάνεις', () => {
    const B = battle({ waves: [[0.1, 'mold'], [0.2, 'mold'], [0.3, 'mold'], [0.4, 'mold']], duration_s: 200 })
    const ev = run(B, 60)
    expect(ev.filter((e) => e.k === 'save')).toHaveLength(3)
    expect(B.state).toBe('lose')
    expect(B.why).toBe('mold')
    expect(B.lids).toBe(0)
  })
  it('διάρρηξη από boss: χάνεις αμέσως, ακόμα κι αν μένουν καπάκια', () => {
    const B = battle({ waves: [[0.1, 'thing']], duration_s: 200 })     // το «Πράγμα» δε βγάζει μικρούς εχθρούς
    run(B, 120)
    expect(B.state).toBe('lose')
    expect(B.why).toBe('boss')
    expect(B.lids).toBe(3)
  })
  it('νίκη στο τέλος του χρόνου, και με εχθρούς ακόμα στο ράφι', () => {
    const B = battle({ waves: [[1, 'mold']], duration_s: 8 })
    const ev = run(B, 9)
    expect(B.state).toBe('win')
    expect(B.foes.length).toBeGreaterThan(0)
    expect(ev.at(-1)).toEqual({ k: 'win' })
  })
  it('κίνηση του Ταπ: βγάζει έναν εχθρό, 26 σε boss, επαναφόρτιση 22 s· όχι με no-tap-move', () => {
    const B = battle({ waves: [[0.1, 'mold'], [0.1, 'leftover']], duration_s: 100 })
    run(B, 0.2)
    const [m, boss] = [B.foes.find((f) => !f.boss)!, B.foes.find((f) => f.boss)!]
    expect(tapMove(B, m)).toBe(true)
    expect(m.gone).toBe(true)
    expect(tapReady(B)).toBe(false)
    run(B, BATTLE.tap_move_cooldown_s + 0.1)
    const hp = boss.hp
    expect(tapMove(B, boss)).toBe(true)
    expect(hp - boss.hp).toBeCloseTo(BATTLE.tap_move_boss_damage)
    const N = battle({ modifier: 'no-tap-move', waves: [[0.1, 'mold']] })
    run(N, 0.2)
    expect(tapMove(N, N.foes[0])).toBe(false)
  })
  it('μιας χρήσης φαγητά δεν είναι ποτέ στόχος', () => {
    const B = battle({ waves: [[0.1, 'mold']], duration_s: 100 }, ['pomegranate'])
    B.ice = 30
    const p = place(B, 'pomegranate', 2, 1)!
    run(B, 0.2)
    const f = B.foes[0]
    f.r = 1
    f.x = p.x + 20
    const x = f.x
    run(B, 0.3)                                                   // πριν το φυτίλι
    expect(f.eat).toBe(false)
    expect(f.x).toBeLessThan(x)
  })
  it('στις πίστες 1–4 οι δύο πρώτοι εχθροί έρχονται στο ράφι ενός σουτέρ', () => {
    const B = createBattle({ level: { ...level(3), waves: [[1, 'mold'], [2, 'mold'], [3, 'mold']] }, deck: deck(['yogurt', 'olives', 'feta']), rng: mulberry32(3) })
    place(B, 'olives', 0, 2)
    const ev = run(B, 1.5).concat(run(B, 1))
    expect(ev.filter((e): e is Extract<GameEvent, { k: 'spawn' }> => e.k === 'spawn').map((e) => e.r)).toEqual([2, 2])
  })
  it('κάθε εχθρός εμφανίζεται, περπατά και πεθαίνει', () => {
    for (const f of FOES) {
      const B = battle({ waves: [[0.1, f.id]], duration_s: 200, shelves: 4 }, ['olives'])
      run(B, 0.2)
      const e = B.foes[0]
      expect(e, f.id).toBeTruthy()
      const x = e.x
      run(B, 2)
      expect(e.x, f.id).toBeLessThan(x)
      for (const o of B.foes) o.hp = Math.min(o.hp, 0.001)
      place(B, 'olives', 0, e.r)
      const ev = run(B, 15)
      expect(ev.some((d) => d.k === 'die' && d.foe === f.id), f.id).toBe(true)
    }
  })
  it('σμήνος: τρία μαζί', () => {
    const B = battle({ waves: [[0.1, 'ant']] })
    run(B, 0.2)
    expect(B.foes).toHaveLength(foe('ant').role === 'swarm' ? 3 : 1)
  })
  it('Μύγα και Μυρωδιά προσπερνούν ένα φαγητό', () => {
    for (const id of ['fly', 'smell']) {
      const B = battle({ waves: [[0.1, id]], duration_s: 200 })
      run(B, 0.2)
      expect(B.foes[0].passes, id).toBe(1)
    }
  })
  it('Κρύο Ρεύμα: αλλάζει ράφι έως δύο φορές όταν βρει φαγητό, μετά δαγκώνει', () => {
    const B = battle({ waves: [[0.1, 'draft']], duration_s: 200, shelves: 2 }, ['feta', 'halloumi', 'egg'])
    B.ice = 99
    run(B, 0.2)
    const f = B.foes[0]
    f.r = 1
    place(B, 'feta', 3, 1)
    place(B, 'halloumi', 1, 2)
    place(B, 'egg', 0, 1)
    const rows = [f.r]
    for (let i = 0; i < 60 * 60 && !f.eat; i++) { step(B); if (rows.at(-1) !== f.r) rows.push(f.r) }
    expect(rows).toEqual([1, 2, 1])
    expect(f.passes).toBe(0)
    expect(f.eat).toBe(true)
    expect(unitAt(B, 3, 1)!.hp).toBe(card('feta').hp)              // το πρώτο φαγητό δεν το άγγιξε
  })
  it('Κρύο Ρεύμα: με φαγητό και στα διπλανά ράφια δεν έχει πού να πάει', () => {
    const B = battle({ waves: [[0.1, 'draft']], duration_s: 200, shelves: 2 }, ['feta', 'halloumi'])
    B.ice = 99
    run(B, 0.2)
    const f = B.foes[0]
    place(B, 'feta', 3, 1)
    place(B, 'halloumi', 3, 2)
    const r = f.r
    run(B, 6)
    expect(f.r).toBe(r)
    expect(f.eat).toBe(true)
  })
  it('Κατσαρίδα: στο σκοτάδι τρέχει, στο φως φαγητού ή με φως πηγαίνει κανονικά· ο Σκόρος σβήνει το φως', () => {
    const speed = (rule: string | null, x: number, moth = false): number => {
      const B = battle({ rule, waves: moth ? [[0.1, 'cockroach'], [0.1, 'moth']] : [[0.1, 'cockroach']], duration_s: 200 }, ['feta'])
      run(B, 0.2)
      const u = place(B, 'feta', 1, 1)!
      const f = B.foes.find((e) => e.def.id === 'cockroach')!
      f.r = 1
      f.x = u.x + x
      const m = B.foes.find((e) => e.def.id === 'moth')
      if (m) { m.r = 1; m.x = u.x + 60 }
      expect(lit(B, 1, f.x)).toBe(!moth && x < LIGHT_R)
      const x0 = f.x
      run(B, 0.5)
      return (x0 - f.x) / 0.5
    }
    const walk = foe('cockroach').speed_px_s
    expect(speed('dark', 200)).toBeCloseTo(walk * 1.8, 0)
    expect(speed('dark', 60)).toBeCloseTo(walk, 0)
    expect(speed(null, 200)).toBeCloseTo(walk, 0)
    expect(speed('dark', 60, true)).toBeCloseTo(walk * 1.8, 0)
  })
})

describe('κάθε κάρτα κάνει κάτι', () => {
  it('μπαίνει, και με εχθρό μπροστά της δρα (βολή, παγάκι, έλεγχος, έκρηξη ή στήριξη)', () => {
    for (const c of CARDS) {
      const B = battle({ waves: [[0.1, 'mold'], [0.1, 'mold']], duration_s: 200, shelves: 4 }, [c.id, 'olives'])
      B.ice = 50
      run(B, 0.2)
      for (const f of B.foes) { f.r = 1; f.x = cx(3) + 10 }
      const col = c.role === 'ice' ? 0 : c.id === 'banana' ? 2 : 1
      if (c.role === 'support') place(B, 'olives', 0, 1)
      const u = place(B, c.id, col, 1)
      expect(u, c.id).not.toBeNull()
      const hp0 = B.foes.reduce((a, f) => a + f.hp, 0)
      const x0 = B.foes.map((f) => f.x)
      const ev = run(B, 12)
      const acted = ev.some((e) => ['shot', 'boom', 'control', 'hit', 'die'].includes(e.k)) || B.cubes.length > 0
        || B.foes.reduce((a, f) => a + f.hp, 0) < hp0 || B.foes.some((f, i) => f.x > (x0[i] ?? 0))
      expect(acted, c.id).toBe(true)
    }
  })
})

describe('κανόνες κόσμων και παραλλαγές', () => {
  it('door-opens: κάθε 25 s, προειδοποίηση 1 s πριν, 3 s ανοιχτή, οι εχθροί παγώνουν και δε δαγκώνουν', () => {
    const B = battle({ rule: 'door-opens', waves: [[0.1, 'mold']], duration_s: 100 })
    const ev = run(B, 24.05)
    expect(ev.filter((e) => e.k === 'door').map((e) => (e as { phase: string }).phase)).toEqual(['warn'])
    run(B, 1)
    const f = B.foes[0]
    const x = f.x
    run(B, 2.5)
    expect(f.x).toBe(x)
    const after = run(B, 1)
    expect(after.some((e) => e.k === 'door' && e.phase === 'close')).toBe(true)
    run(B, 0.5)
    expect(f.x).toBeLessThan(x)
  })
  it('door-opens-often: κάθε 14 s', () => {
    const B = battle({ rule: 'door-opens-often', duration_s: 100 })
    const ev = run(B, 29)
    expect(ev.filter((e) => e.k === 'door' && e.phase === 'open')).toHaveLength(2)
  })
  it('dark / blackout: σκοτάδι από την αρχή / από τη μέση του χρόνου', () => {
    const D = battle({ rule: 'dark', duration_s: 60 })
    expect(D.dark).toBe(true)
    const K = battle({ rule: 'blackout', duration_s: 60 })
    run(K, 29)
    expect(K.dark).toBe(false)
    const ev = run(K, 2)
    expect(K.dark).toBe(true)
    expect(ev).toContainEqual({ k: 'rule', rule: 'blackout' })
  })
  it('cold: κάθε 14 s παγώνει ένα φαγητό, 3 πατήματα το σπάνε· η Φακές σούπα προστατεύει τα διπλανά', () => {
    const B = battle({ rule: 'cold', duration_s: 100 }, ['olives', 'feta'])
    B.ice = 30
    const u = place(B, 'olives', 0, 1)!
    const ev = run(B, 14.1)
    expect(u.frozen).toBe(3)
    expect(ev.some((e) => e.k === 'freeze')).toBe(true)
    tapIce(B, u); tapIce(B, u)
    expect(u.frozen).toBe(1)
    tapIce(B, u)
    expect(u.frozen).toBe(0)
    const S = battle({ rule: 'cold', duration_s: 100 }, ['olives', 'lentil-soup'])
    S.ice = 30
    const o = place(S, 'olives', 0, 1)!
    place(S, 'lentil-soup', 1, 1)
    run(S, 60)
    expect(o.frozen).toBe(0)
  })
  it('blizzard: κάθε 30 s παγώνει ολόκληρο ράφι', () => {
    const B = battle({ rule: 'blizzard', duration_s: 100, shelves: 2 }, ['olives', 'chickpeas', 'feta', 'onion'])
    B.ice = 40
    const row1 = [place(B, 'olives', 0, 1)!, place(B, 'chickpeas', 1, 1)!]
    const row2 = [place(B, 'feta', 0, 2)!, place(B, 'onion', 1, 2)!]
    const ev = run(B, 30.1)
    const all = (us: typeof row1): boolean => us.every((u) => u.frozen > 0)
    const none = (us: typeof row1): boolean => us.every((u) => u.frozen === 0)
    expect((all(row1) && none(row2)) || (all(row2) && none(row1))).toBe(true)
    expect(ev).toContainEqual({ k: 'rule', rule: 'blizzard' })
  })
  it('low-ice: ξεκινά με 4, παγάκια κάθε 8 s· half-ice: κάθε 9 s', () => {
    const L = battle({ rule: 'low-ice' })
    expect(L.ice).toBe(4)
    expect(L.dropEvery).toBe(8)
    expect(battle({ modifier: 'half-ice' }).dropEvery).toBe(9)
    expect(battle().dropEvery).toBe(BATTLE.falling_ice_every_s)
  })
  it('deck-4: η τράπουλα κόβεται στις 4· fast-foes ×1,25· mini-boss στο 80% με 40% ζωή', () => {
    expect(battle({ modifier: 'deck-4', deck_size: 5 }).deck).toHaveLength(4)
    expect(battle({ modifier: 'fast-foes' }).speed).toBe(1.25)
    const M = battle({ modifier: 'mini-boss', world: 'night', duration_s: 100, foe_hp_multiplier: 2 })
    const q = M.queue.find((x) => x.foe.role === 'boss')!
    expect(q.t).toBe(80)
    expect(q.hpMul).toBeCloseTo(0.8)
  })
  it('foreign-rule: προσθέτει τον κανόνα του επόμενου κόσμου', () => {
    expect([...battle({ modifier: 'foreign-rule', world: 'day' }).rules]).toEqual(['dark'])
    expect([...battle({ modifier: 'foreign-rule', world: 'night' }).rules]).toEqual(['cold'])
    expect([...battle({ modifier: 'foreign-rule', world: 'freezer' }).rules]).toEqual(['door-opens'])
  })
  it('όλες οι 84 πίστες φτιάχνουν μάχη χωρίς σφάλμα και τρέχουν 5 s', () => {
    for (const L of LEVELS) {
      const B = createBattle({ level: L, deck: deck(['yogurt', 'olives', 'feta']), rng: mulberry32(L.level) })
      advance(B, 5)
      expect(['play', 'win', 'lose']).toContain(B.state)
    }
  })
})
