// Συλλογή καρτών (docs/game/README.md): οι τρεις αρχικές και ό,τι έφεραν τα πακέτα. Κάθε κάρτα υπάρχει μία φορά και έχει πάντα
// τις ίδιες ιδιότητες: ούτε διπλές ούτε επίπεδα. Ποια κάρτα βγαίνει το αποφασίζει ο server (backend/rule_engine/card_rules.py).
import { CARDS } from './cards'
import { MAX_LEVELS } from './levels'
import type { CardDef } from './types'

/** Όσα μετρούν το πολύ για ένα πακέτο: ίδια με MAX_MEALS / MAX_GROUPS του card_rules.py (το ελέγχει test). */
export const MAX_MEALS = 4
export const MAX_GROUPS = 5
/** Ημέρες καταγραφής από τις οποίες βγαίνουν ασυνήθιστες, σπάνιες και επικές κάρτες: ίδιες με SET_OPENS_AT του card_rules.py. */
export const SET_OPENS_AT = [1, 8, 22] as const

/** ids: κάρτες από ανοιγμένα πακέτα. Οι αρχικές μετρούν πάντα. */
export const ownedCards = (ids: readonly string[]): CardDef[] => CARDS.filter((c) => c.set === 0 || ids.includes(c.id))

/** Πίστες που έχουν ανοίξει (ίδιος τύπος με τον server· η αλήθεια είναι το GET /game/state). */
export const levelsOpen = (loggedDays: number): number => (loggedDays <= 0 ? 1 : Math.min(MAX_LEVELS, loggedDays + 2))

/** Οι καινούριες κάρτες των πακέτων με τη σειρά που βγαίνουν. Άγνωστος κωδικός ή κάρτα που υπάρχει ήδη: αγνοείται. */
export function newCards(before: readonly string[], ids: readonly string[]): CardDef[] {
  const have = new Set(ownedCards(before).map((c) => c.id))
  const out: CardDef[] = []
  for (const id of ids) {
    const card = CARDS.find((c) => c.id === id)
    if (!card || have.has(id)) continue
    have.add(id)
    out.push(card)
  }
  return out
}
