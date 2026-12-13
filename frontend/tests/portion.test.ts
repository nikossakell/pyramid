// Μερίδα (Απόφαση 2026-12-10): διαλέγεται ΜΟΝΟ στο S08 πριν την αποθήκευση. Προεπιλογή medium, η μερίδα της πρότασης
// κρατιέται, η επιλογή μπαίνει στο σώμα του /meals/confirm και στην ουρά offline. Κανένας δρόμος δεν αλλάζει μερίδα
// αποθηκευμένου γεύματος (καμία PATCH/PUT σε γεύματα, καμία ενέργεια store που αγγίζει αποθηκευμένο γεύμα).
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { installBrowser } from './helpers/browser'

const confirmMeal = vi.hoisted(() => vi.fn())
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()), confirmMeal }))

import { DEFAULT_PORTION, useLogStore } from '@/stores/log'
import { useQueueStore } from '@/stores/queue'
import type { Suggestion } from '@/api/meals'

const food = (id: string) => ({ food_id: id, name_el: id, food_group: 'fruit' })
const suggestion = (id: string, portion: Suggestion['portion'] = null): Suggestion =>
  ({ food_id: id, name_el: id, confidence_word: 'σίγουρο', alternatives: [], portion, components: null })

describe('μερίδα στο S08', () => {
  beforeEach(() => { installBrowser(); setActivePinia(createPinia()); confirmMeal.mockReset() })

  it('προεπιλογή medium για φαγητό από αναζήτηση και για πρόταση χωρίς μερίδα', () => {
    const log = useLogStore()
    log.addFood(food('apple'))
    log.applySuggestions('camera', 'a1', [suggestion('bread')])
    expect(DEFAULT_PORTION).toBe('medium')
    expect(log.items.map((i) => i.portion)).toEqual(['medium', 'medium'])
  })

  it('η μερίδα της πρότασης κρατιέται· η επιλογή του παιδιού μπαίνει στο σώμα', () => {
    const log = useLogStore()
    log.applySuggestions('camera', 'a1', [suggestion('lentils', 'large'), suggestion('bread')])
    log.setPortion(log.items[1].key, 'small')
    expect(log.body().items).toEqual([
      { food_id: 'lentils', portion: 'large', ai_suggested: true },
      { food_id: 'bread', portion: 'small', ai_suggested: true },
    ])
  })

  it('η εναλλακτική κρατά τη μερίδα που διάλεξε το παιδί', () => {
    const log = useLogStore()
    log.applySuggestions('text', 'a1', [{ ...suggestion('x'), food_id: null, alternatives: [{ food_id: 'apple', name_el: 'Μήλο' }] }])
    log.setPortion(log.items[0].key, 'large')
    log.chooseAlternative(log.items[0].key, { food_id: 'apple', name_el: 'Μήλο' })
    expect(log.body().items[0]).toMatchObject({ food_id: 'apple', portion: 'large' })
  })

  it('η ουρά offline κρατά τη μερίδα και τη στέλνει όπως ήταν', async () => {
    const log = useLogStore()
    log.addFood(food('apple'))
    log.setPortion(log.items[0].key, 'small')
    const queue = useQueueStore()
    queue.enqueue({ body: log.body(), names: ['apple'], groups: ['fruit'] })
    expect(JSON.parse(localStorage.getItem('pyramid.queue.v1')!)[0].body.items[0].portion).toBe('small')
    confirmMeal.mockResolvedValue({})
    await queue.flush()
    expect(confirmMeal.mock.calls[0][0].items[0].portion).toBe('small')
  })
})

describe('καμία αλλαγή μερίδας μετά την αποθήκευση', () => {
  const SRC = join(__dirname, '..', 'src')
  const files = (dir: string): string[] => readdirSync(dir).flatMap((f) => {
    const p = join(dir, f)
    return statSync(p).isDirectory() ? files(p) : /\.(ts|vue)$/.test(f) ? [p] : []
  })
  const all = files(SRC).map((p) => ({ p, s: readFileSync(p, 'utf-8') }))

  it('καμία PATCH/PUT σε /meals από τον client', () => {
    const calls = all.flatMap(({ p, s }) => [...s.matchAll(/api\.patch[^(]*\(\s*[`'"]([^`'"]+)/g)].map((m) => `${p}: ${m[1]}`))
    expect(calls.every((c) => c.endsWith(': /me'))).toBe(true)
    expect(all.some(({ s }) => /method:\s*'PUT'|'PUT'\s*\|/.test(s))).toBe(false)
    expect(all.some(({ s }) => /\/meals\/[^'"`]*['"`]\s*,\s*\{[^}]*method:\s*'PATCH'/.test(s))).toBe(false)
  })

  it('το meals store δεν έχει ενέργεια που αλλάζει μερίδα αποθηκευμένου γεύματος', () => {
    const meals = all.find(({ p }) => p.endsWith(join('stores', 'meals.ts')))!.s
    expect(meals).not.toMatch(/\.portion\s*=/)
    expect(all.filter(({ p }) => !p.endsWith(join('stores', 'log.ts'))).some(({ s }) => /\.portion\s*=(?!=)/.test(s))).toBe(false)
  })
})
