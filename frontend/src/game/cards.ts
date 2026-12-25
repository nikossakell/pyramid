// Οι 27 κάρτες του Fridge Fight (data/cards.json), με έλεγχο στη φόρτωση. Σταθερή σειρά: αρχικές, μετά οι τρεις ομάδες των πακέτων.
import raw from './data/cards.json'
import type { BattleConfig, CardDef, CardRole } from './types'

const ROLES: readonly CardRole[] = ['ice', 'shoot', 'wall', 'control', 'burst', 'support']

/** R1/R2 στα κείμενα του παιχνιδιού: καμία θρεπτική τιμή, θερμίδα, βάρος, γραμμάριο, ποσοστό ή γλώσσα δίαιτας. Οι αριθμοί
 *  του παιχνιδιού (παγάκια, «3 ράφια», «Μέρα 9») επιτρέπονται. */
export const NUTRITION_TERMS = /%|θερμίδ|θερμιδ|kcal|\bcal\b|γραμμάρ|\d\s*(γρ|g|kg|mg)\b|κιλ[όοά]|βάρο|βάρη|ζυγ[ίι]|πρωτεΐν|πρωτειν|υδατάνθρακ|λιπαρ|λίπο|ζάχαρ|βιταμ|σίδηρ|ασβέστ|νάτρι|φυτικ[έε]ς ίνες|δίαιτ|διαιτ|παχαίν|παχύ|αδυνατ|υγιειν|ανθυγιειν|καλό φαγητό|κακό φαγητό/i

export interface CardsFile {
  version: string
  battle: BattleConfig
  cards: CardDef[]
}

export function validateCards(file: CardsFile): CardsFile {
  const fail = (m: string): never => { throw new Error(`cards.json: ${m}`) }
  if (!Array.isArray(file.cards) || file.cards.length === 0) fail('no cards')
  const seen = new Set<string>()
  let prev = 0
  for (const c of file.cards) {
    if (!/^[a-z][a-z0-9-]*$/.test(c.id)) fail(`bad id ${c.id}`)
    if (seen.has(c.id)) fail(`duplicate id ${c.id}`)
    seen.add(c.id)
    if (!ROLES.includes(c.role)) fail(`${c.id}: unknown role ${c.role}`)
    if (!(c.cost > 0) || !(c.cooldown_s > 0)) fail(`${c.id}: cost / cooldown`)
    if (c.hp !== null && !(c.hp > 0)) fail(`${c.id}: hp`)
    if (![0, 1, 2, 3].includes(c.set) || c.set < prev) fail(`${c.id}: set must not decrease`)
    prev = c.set
    if (!c.name_el || !c.effect_el) fail(`${c.id}: texts`)
    if (NUTRITION_TERMS.test(c.name_el + ' ' + c.effect_el)) fail(`${c.id}: nutrition term in text`)
    if (typeof c.params !== 'object' || c.params === null) fail(`${c.id}: params`)
  }
  if (!file.cards.some((c) => c.set === 0)) fail('no starter card')
  return file
}

export const CARDS_FILE: CardsFile = validateCards(raw as unknown as CardsFile)
export const CARDS: readonly CardDef[] = CARDS_FILE.cards
export const BATTLE: BattleConfig = CARDS_FILE.battle
export const CARD_BY_ID: ReadonlyMap<string, CardDef> = new Map(CARDS.map((c) => [c.id, c]))

export function card(id: string): CardDef {
  const c = CARD_BY_ID.get(id)
  if (!c) throw new Error(`unknown card ${id}`)
  return c
}

/** Αριθμητική παράμετρος κάρτας (με προεπιλογή αν λείπει). */
export function num(c: CardDef, key: string, fallback: number): number {
  const v = c.params[key]
  return typeof v === 'number' ? v : fallback
}
