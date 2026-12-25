// Fridge Fight, η μάχη στην οθόνη (src/game/play.ts) χωρίς DOM: φάσεις, ρολόι της πίστας 1 που περιμένει το πρώτο
// φαγητό, tutorial, είσοδος (δάχτυλο, πληκτρολόγιο), μάζεμα παγακιού, Ταπ, μείωση κίνησης, σωματίδια σε σταθερή δεξαμενή.
import { describe, expect, it } from 'vitest'
import { Session } from '@/game/play'
import { card } from '@/game/cards'
import { level } from '@/game/levels'
import { cx, DT, floorY, X0 } from '@/game/engine'
import { GAME } from '@/lib/copy'
import type { CardDef } from '@/game/types'

const deck = (...ids: string[]): CardDef[] => ids.map(card)
const DAY1 = deck('yogurt', 'olives', 'feta')
function ticks(s: Session, seconds: number): void { for (let i = 0; i < Math.round(seconds / DT); i++) s.tick(DT) }
function toRun(s: Session): void { s.start(); ticks(s, 1); expect(s.phase).toBe('run') }

describe('φάσεις', () => {
  it('έτοιμο → πόρτα → μάχη· στην πόρτα σβήνει το φως, με μείωση κίνησης η πόρτα κόβει', () => {
    const s = new Session({ level: level(2), deck: DAY1, seed: 1 })
    expect(s.phase).toBe('ready')
    s.start()
    ticks(s, 0.5)
    expect(s.phase).toBe('door')
    expect(s.light).toBe(0)
    ticks(s, 1)
    expect(s.phase).toBe('run')
    const c = new Session({ level: level(2), deck: DAY1, seed: 1, calm: true })
    c.start()
    expect(c.door).toBe(1)
    ticks(c, 0.2)
    expect(c.shake).toBe(0)
  })
  it('πίστα 1: το ρολόι περιμένει το πρώτο φαγητό', () => {
    const s = new Session({ level: level(1), deck: DAY1, seed: 2 })
    toRun(s)
    const start = s.clockText()
    ticks(s, 5)
    expect(s.clockText()).toBe(start)
    expect(s.selectCard('olives')).toBe(true)
    s.pointer(cx(0), floorY(1) - 30)
    expect(s.B.units).toHaveLength(1)
    ticks(s, 5)
    expect(s.clockText()).not.toBe(start)
  })
  it('νίκη / ήττα (DevPanel) τελειώνουν τη μάχη', () => {
    const s = new Session({ level: level(3), deck: DAY1, seed: 3 })
    toRun(s)
    s.forceEnd(false)
    ticks(s, 0.1)
    expect(s.phase).toBe('over')
    expect(s.B.state).toBe('lose')
  })
})

describe('tutorial της πίστας 1, μία γραμμή τη φορά', () => {
  it('Ελιές → ράφι → παγάκι → «έρχεται κάτι»', () => {
    const s = new Session({ level: level(1), deck: DAY1, seed: 4 })
    toRun(s)
    expect(s.say).toBe(GAME.tutorial.pick_card)
    s.selectCard('olives')
    ticks(s, DT)
    expect(s.say).toBe(GAME.tutorial.place)
    s.pointer(cx(1), floorY(2) - 30)
    ticks(s, DT)
    expect(s.say).toBe('')
    ticks(s, 8)
    expect(s.say).toBe(GAME.tutorial.ice)
    const cube = s.B.cubes[0]
    s.pointer(cube.x, cube.y)
    ticks(s, DT)
    expect(s.say).toBe(GAME.tutorial.coming)
  })
})

describe('είσοδος', () => {
  it('πάτημα σε φαγητό: «Βγάλ\' το»· τα μιας χρήσης δεν ανοίγουν μενού', () => {
    const s = new Session({ level: level(5), deck: deck('olives', 'pomegranate', 'yogurt', 'feta', 'chickpeas'), seed: 5 })
    toRun(s)
    s.B.ice = 50
    s.selectCard('olives')
    s.pointer(cx(2), floorY(1) - 30)
    s.pointer(cx(2), floorY(1) - 30)
    expect(s.pop).not.toBeNull()
    s.removePop()
    ticks(s, DT)
    expect(s.B.units).toHaveLength(0)
    s.selectCard('pomegranate')
    s.pointer(cx(4), floorY(2) - 30)
    s.pointer(cx(4), floorY(2) - 30)
    expect(s.pop).toBeNull()
  })
  it('πληκτρολόγιο: βελάκια στα ενεργά ράφια, Enter τοποθετεί, ανακοίνωση στο aria-live', () => {
    const s = new Session({ level: level(2), deck: DAY1, seed: 6 })
    toRun(s)
    s.moveCursor(0, -5)
    expect(s.cursor.r).toBe(s.B.lanes[0])
    s.moveCursor(2, 1)
    expect(s.cursor).toEqual({ c: 2, r: s.B.lanes[1] })
    expect(s.live).not.toBe('')
    s.selectCard('feta')
    s.enterCursor()
    expect(s.B.units.map((u) => [u.card.id, u.c, u.r])).toEqual([['feta', 2, s.B.lanes[1]]])
  })
  it('παγάκι: ακτίνα αφής 27· με το πληκτρολόγιο μαζεύεται από τη θέση όπου έπεσε', () => {
    const s = new Session({ level: level(2), deck: DAY1, seed: 7 })
    toRun(s)
    ticks(s, 8)
    const c = s.B.cubes[0]
    const ice = s.B.ice
    s.pointer(c.x + 30, c.y)
    expect(s.B.ice).toBe(ice)
    const col = Math.floor((c.x - X0) / 62)
    const row = s.B.lanes.find((r) => Math.abs(floorY(r) - 16 - c.to) < 1)!
    s.cursor = { c: col, r: row }
    ticks(s, 6)
    s.enterCursor()
    expect(s.B.ice).toBe(ice + 1)
  })
  it('Ταπ: επιλογή → πάτημα σε εχθρό τον κλείνει μέσα, μετά περιμένει', () => {
    const s = new Session({ level: level(3), deck: DAY1, seed: 8 })
    toRun(s)
    s.selectCard('olives')
    s.pointer(cx(0), floorY(s.B.lanes[0]) - 30)
    ticks(s, 30)
    const f = s.B.foes.find((x) => x.hp > 0)
    expect(f).toBeTruthy()
    s.toggleTap()
    expect(s.sel).toBe('tap')
    s.pointer(f!.x, floorY(f!.r) - 28)
    expect(s.sel).toBeNull()
    expect(s.B.tapCd).toBeGreaterThan(0)
  })
})

describe('απόδοση', () => {
  it('τα σωματίδια ζουν σε σταθερή δεξαμενή, ό,τι κι αν γίνει', () => {
    const s = new Session({ level: level(12), deck: deck('olives', 'yogurt', 'pomegranate', 'feta', 'chickpeas'), seed: 9 })
    const pool = s.fx.pool
    toRun(s)
    s.B.ice = 999
    for (let i = 0; i < 40; i++) { s.selectCard('pomegranate'); s.pointer(cx(i % 5), floorY(s.B.lanes[i % s.B.lanes.length]) - 30); ticks(s, 1) }
    expect(s.fx.pool).toBe(pool)
    expect(pool).toHaveLength(320)
  })
  it('μείωση κίνησης: χωρίς σκόνη και τράνταγμα, και με αλλαγή την ώρα της μάχης', () => {
    const s = new Session({ level: level(2), deck: DAY1, seed: 10 })
    toRun(s)
    s.setCalm(true)
    s.fx.puff(10, 10, ['#fff'], 20, 50, Math.random)
    expect(s.fx.active).toBe(0)
    s.fx.ring(10, 10, 20, 1, '#fff')
    expect(s.fx.active).toBe(1)
  })
})
