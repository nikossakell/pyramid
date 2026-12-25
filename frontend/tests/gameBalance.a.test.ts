import { describe, expect, it } from 'vitest'
import { winRate } from '@/game/bot'
import { card } from '@/game/cards'
import { level } from '@/game/levels'
import { balanceTests } from './helpers/gameBalance'

describe('ισορροπία, πίστες 1–21', () => balanceTests(1, 21))

describe('πρώτη μέρα', () => {
  it('πίστες 1–3 ≥95% μόνο με Γιαούρτι, Ελιές και Φέτα', () => {
    const deck = ['yogurt', 'olives', 'feta'].map(card)
    for (const n of [1, 2, 3]) expect(winRate(level(n), deck, 40, undefined, 2000 + n), `πίστα ${n}`).toBeGreaterThanOrEqual(0.95)
  })
})
