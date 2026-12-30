// Γρήγορος έλεγχος ισορροπίας (prompt §4): σταθερά seeds, 40 μάχες ανά πίστα, ±10 μονάδες από τον στόχο του μέτριου bot.
// Χωρισμένος σε 4 αρχεία ώστε το vitest να τα τρέχει παράλληλα (κάτω από 60 s συνολικά).
import { expect, it } from 'vitest'
import { band, measureLevel } from '@/game/bot'
import { LEVELS } from '@/game/levels'

export const BATTLES = 40
export const SLACK = 0.1

export function balanceTests(from: number, to: number): void {
  for (const L of LEVELS.filter((l) => l.level >= from && l.level <= to)) {
    it(`πίστα ${L.level}: νίκες μέτριου bot μέσα στον στόχο ±10`, () => {
      const [lo, hi] = band(L.level)
      const r = measureLevel(L, BATTLES)
      expect(r, `πίστα ${L.level}: ${r.toFixed(2)} έναντι [${lo}, ${hi}]`).toBeGreaterThanOrEqual(lo - SLACK - 1e-9)
      expect(r, `πίστα ${L.level}: ${r.toFixed(2)} έναντι [${lo}, ${hi}]`).toBeLessThanOrEqual(hi + SLACK + 1e-9)
    }, 30_000)
  }
}
