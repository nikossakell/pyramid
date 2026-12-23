/**
 * Ταπ: η τύχη του μασκότ (docs/mascot.md, κανόνας 3). Η αδεξιότητα είναι ΜΟΝΟ τυχαία: shouldBeClumsy παίρνει μόνο την
 * πηγή τυχαιότητας, κανένα γεύμα, φαγητό, μερίδα ή πλήθος (tests/mascot.test.ts ελέγχει και την υπογραφή της).
 */
export type Rng = () => number

/** Πιθανότητα «αδέξιου» Ταπ σε μια αποθήκευση: ίδια για κάθε γεύμα και μερίδα. */
export const TAP_CLUMSY_P = 1 / 6
/** Σπάνιο emote: η μπάλα βγαίνει από το καπάκι σε 1 στα 50 πατήματα. */
export const TAP_BALL_P = 1 / 50
/** Βλεφάρισμα σε ηρεμία: κάθε 4–7 s. */
export const TAP_BLINK_MIN_MS = 4000
export const TAP_BLINK_MAX_MS = 7000

export const defaultRng: Rng = () => Math.random()

/** Μόνο η πηγή τυχαιότητας· μην προσθέσεις ποτέ όρισμα για το γεύμα. */
export function shouldBeClumsy(rng: Rng): boolean {
  return rng() < TAP_CLUMSY_P
}

export function shouldPopBall(rng: Rng): boolean {
  return rng() < TAP_BALL_P
}

export function blinkDelay(rng: Rng): number {
  return TAP_BLINK_MIN_MS + Math.floor(rng() * (TAP_BLINK_MAX_MS - TAP_BLINK_MIN_MS + 1))
}

/** Ντετερμινιστική πηγή (mulberry32) για τις δοκιμές. */
export function seededRng(seed: number): Rng {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}
