// Οι 84 πίστες (data/levels.json): 28 ανά κόσμο με τη σειρά, Μέρα 1–28, Νύχτα 29–56, Κατάψυξη 57–84.
import raw from './data/levels.json'
import { FOE_BY_ID } from './foes'
import type { LevelDef, ModifierId, RuleId, WorldId } from './types'

export const RULES: readonly RuleId[] = ['door-opens', 'door-opens-often', 'dark', 'blackout', 'cold', 'blizzard', 'low-ice']
export const MODIFIERS: readonly ModifierId[] = ['half-ice', 'deck-4', 'no-tap-move', 'fast-foes', 'foreign-rule', 'mini-boss']
export const MAX_LEVELS = 84
export const WORLDS: readonly WorldId[] = ['day', 'night', 'freezer']
export const PER_WORLD = MAX_LEVELS / WORLDS.length

export function validateLevels(file: { levels: LevelDef[] }): LevelDef[] {
  const fail = (m: string): never => { throw new Error(`levels.json: ${m}`) }
  if (file.levels.length !== MAX_LEVELS) fail('expected 84 levels')
  file.levels.forEach((l, i) => {
    if (l.level !== i + 1) fail(`level ${i + 1} out of order`)
    if (l.world !== WORLDS[Math.floor(i / PER_WORLD)]) fail(`${l.level}: world ${l.world}`)
    if (![2, 3, 4].includes(l.shelves)) fail(`${l.level}: shelves`)
    if (!(l.duration_s > 0) || !(l.deck_size >= 3 && l.deck_size <= 5)) fail(`${l.level}: duration / deck`)
    if (!(l.foe_hp_multiplier > 0)) fail(`${l.level}: hp multiplier`)
    if (l.rule !== null && !RULES.includes(l.rule)) fail(`${l.level}: rule ${l.rule}`)
    if (l.modifier !== null && !MODIFIERS.includes(l.modifier)) fail(`${l.level}: modifier ${l.modifier}`)
    let prev = 0
    for (const [t, id] of l.waves) {
      if (!FOE_BY_ID.has(id)) fail(`${l.level}: unknown foe ${id}`)
      if (t < prev || t >= l.duration_s) fail(`${l.level}: wave time ${t}`)
      prev = t
    }
    if (!l.name_el) fail(`${l.level}: name`)
  })
  return file.levels
}

export const LEVELS: readonly LevelDef[] = validateLevels(raw as unknown as { levels: LevelDef[] })

export function level(n: number): LevelDef {
  const l = LEVELS[n - 1]
  if (!l) throw new Error(`unknown level ${n}`)
  return l
}

const NEXT_WORLD_RULE: Record<WorldId, RuleId> = { day: 'dark', night: 'cold', freezer: 'door-opens' }

/** Οι κανόνες που ισχύουν στη μάχη: ο κανόνας της πίστας, συν «κανόνας από άλλο κόσμο» (επόμενος κόσμος). */
export function activeRules(l: LevelDef): RuleId[] {
  const out: RuleId[] = l.rule ? [l.rule] : []
  if (l.modifier === 'foreign-rule') out.push(NEXT_WORLD_RULE[l.world])
  return out
}

export const deckSize = (l: LevelDef): number => (l.modifier === 'deck-4' ? Math.min(4, l.deck_size) : l.deck_size)
