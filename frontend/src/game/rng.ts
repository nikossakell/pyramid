// Seeded RNG (mulberry32). Η μηχανή δεν καλεί ποτέ Math.random: ίδιο seed και ίδιες κινήσεις δίνουν ίδια μάχη.
export type Rng = () => number

export function mulberry32(seed: number): Rng {
  let s = seed | 0
  return () => {
    s = (s + 0x6d2b79f5) | 0
    let t = Math.imul(s ^ (s >>> 15), 1 | s)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Ακέραιος στο [0, n). */
export const pick = (rng: Rng, n: number): number => Math.min(n - 1, Math.floor(rng() * n))
