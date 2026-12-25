// Fridge Fight: κάρτες από πακέτα (src/game/economy.ts), πίστες που ανοίγουν, και το πρότυπο παιδί του bot. Οι κανόνες των
// πακέτων είναι στον server (backend/rule_engine/card_rules.py) και έχουν δικά τους τεστ.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { band, ownedAt, TYPICAL } from '@/game/bot'
import { CARDS } from '@/game/cards'
import { levelsOpen, MAX_GROUPS, MAX_MEALS, newCards, ownedCards, SET_OPENS_AT } from '@/game/economy'
import { PACK_CARDS } from '@/stores/game'

const PY = readFileSync(resolve(__dirname, '../../backend/rule_engine/card_rules.py'), 'utf-8')
const packs = JSON.parse(readFileSync(resolve(__dirname, '../../docs/game/tuning/packs.json'), 'utf-8')) as {
  version: string; order: string[]; profiles: Record<string, { by_day: { owned: number }[] }> }

describe('κάρτες από πακέτα', () => {
  it('χωρίς πακέτα: Γιαούρτι, Ελιές και Φέτα· με πακέτα, κάθε κάρτα μία φορά', () => {
    expect(ownedCards([]).map((c) => c.id)).toEqual(['yogurt', 'olives', 'feta'])
    expect(ownedCards(['tomato', 'tomato', 'no-such-card']).map((c) => c.id)).toEqual(['yogurt', 'olives', 'feta', 'tomato'])
  })
  it('αποκάλυψη: μόνο καινούριες κάρτες, η καθεμία μία φορά', () => {
    const before = ['corn']
    expect(newCards(before, ['tomato', 'corn', 'tomato', 'olives', 'no-such-card']).map((c) => c.id)).toEqual(['tomato'])
    expect(before).toEqual(['corn'])
    expect(newCards([], [])).toEqual([])
  })
  it('καμία αναβάθμιση: ούτε επίπεδα, ούτε διπλές, ούτε δυνάμωμα (2026-12-25)', () => {
    for (const f of ['economy', 'engine', 'cards', 'types', 'play', 'bot', 'useCollection']) {
      const src = readFileSync(resolve(__dirname, `../src/game/${f}.ts`), 'utf-8')
      expect(src, f).not.toMatch(/boost|levelPower|cardLevel|level3|copies|MAX_CARD_LEVEL/)
    }
    expect(JSON.stringify(CARDS)).not.toMatch(/boost|level3/)
    expect(PY).not.toMatch(/MAX_COPIES|second_card/)
  })
  it('τα όρια του μετρητή είναι τα όρια του server', () => {
    expect(PY).toContain(`MAX_MEALS = ${MAX_MEALS}\n`)
    expect(PY).toContain(`MAX_GROUPS = ${MAX_GROUPS}\n`)
    expect(PY).toContain(`SET_OPENS_AT = (${SET_OPENS_AT.join(', ')})\n`)
    expect(PACK_CARDS).toBe(CARDS.filter((c) => c.set > 0).length)
  })
})

describe('πίστες που ανοίγουν', () => {
  it('1 χωρίς καταγραφές, μετά ημέρες + 2, ως 84', () => {
    expect([0, 1, 2, 7, 81, 82, 200].map(levelsOpen)).toEqual([1, 3, 4, 9, 83, 84, 84])
  })
})

describe('πρότυπο παιδί του bot', () => {
  it('ίδιο με την προσομοίωση των πακέτων (docs/game/tuning/packs.json, προφίλ typical)', () => {
    expect(PY).toContain(`CARD_RULES_VERSION = "${packs.version}"`)
    expect(packs.order).toEqual(CARDS.map((c) => c.id))
    for (const t of TYPICAL.filter((x) => x.days > 0)) {
      const sim = packs.profiles.typical.by_day[t.days - 1]
      expect(Math.abs(sim.owned - t.owned), `ημέρα ${t.days}`).toBeLessThan(0.4)
    }
  })
  it('οι κάρτες δεν λιγοστεύουν ποτέ· οι στόχοι σφίγγουν μέσα σε κάθε κόσμο', () => {
    for (let n = 2; n <= 84; n++) {
      expect(ownedAt(n).length).toBeGreaterThanOrEqual(ownedAt(n - 1).length)
    }
    expect(ownedAt(1)).toHaveLength(3)
    for (const first of [1, 29, 57]) expect(band(first)[0]).toBeGreaterThan(band(first + 27)[0])
    expect([28, 56, 84].map((n) => band(n)[0])).toEqual([0.58, 0.52, 0.45])
  })
})
