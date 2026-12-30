// Οι 18 εχθροί (data/foes.json): μούχλα, μυρωδιές, έντομα, αποφάγια, πάχνη. Ποτέ ομάδα τροφίμων (R2).
import raw from './data/foes.json'
import type { FoeDef, FoeRole, WorldId } from './types'

const ROLES: readonly FoeRole[] = ['basic', 'swarm', 'armored', 'fast', 'special', 'boss']
const WORLDS: readonly WorldId[] = ['day', 'night', 'freezer']

export function validateFoes(file: { foes: FoeDef[] }): FoeDef[] {
  const fail = (m: string): never => { throw new Error(`foes.json: ${m}`) }
  const seen = new Set<string>()
  for (const f of file.foes) {
    if (seen.has(f.id)) fail(`duplicate id ${f.id}`)
    seen.add(f.id)
    if (!ROLES.includes(f.role)) fail(`${f.id}: role`)
    if (!WORLDS.includes(f.world)) fail(`${f.id}: world`)
    if (!(f.hp > 0) || !(f.speed_px_s > 0) || !(f.bite_per_s > 0)) fail(`${f.id}: numbers`)
    if (/\d/.test(f.name_el)) fail(`${f.id}: digit in name`)
    if (!f.about_el || !f.tip_el) fail(`${f.id}: text`)
  }
  for (const w of WORLDS) for (const r of ROLES)
    if (!file.foes.some((f) => f.world === w && f.role === r)) fail(`missing ${w} ${r}`)
  return file.foes
}

export const FOES: readonly FoeDef[] = validateFoes(raw as unknown as { foes: FoeDef[] })
export const FOE_BY_ID: ReadonlyMap<string, FoeDef> = new Map(FOES.map((f) => [f.id, f]))

export function foe(id: string): FoeDef {
  const f = FOE_BY_ID.get(id)
  if (!f) throw new Error(`unknown foe ${id}`)
  return f
}

export const foeOf = (world: WorldId, role: FoeRole): FoeDef => FOES.find((f) => f.world === world && f.role === role)!
