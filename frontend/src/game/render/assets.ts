// Assets της μάχης: τα 3 φύλλα sprites (atlas) και τα SVG κάθε κόσμου. Όλα από το bundle (Vite), κανένα εξωτερικό
// αίτημα. Τα SVG των foods/foes/fx/tap ΔΕΝ μπαίνουν: είναι η πηγή των φύλλων (docs/game/ASSETS.md).
import foodsJson from '../assets/atlas/foods.json'
import foesJson from '../assets/atlas/foes.json'
import fxJson from '../assets/atlas/fx.json'
import foodsWebp from '../assets/atlas/foods.webp'
import foesWebp from '../assets/atlas/foes.webp'
import fxWebp from '../assets/atlas/fx.webp'
import type { WorldId } from '../types'

/** [x, y, πλάτος, ύψος, ax, ay] σε pixel του φύλλου (κλίμακα 3). (ax, ay): πόδια, ή κέντρο για τα εφέ. */
export type SpriteEntry = readonly [number, number, number, number, number, number]
export interface AtlasFile { image: string; scale: number; width: number; height: number; sprites: Record<string, number[]> }
export interface Atlas { img: CanvasImageSource; scale: number; sprites: Record<string, SpriteEntry> }

export const ATLAS_FILES = { foods: foodsJson as AtlasFile, foes: foesJson as AtlasFile, fx: fxJson as AtlasFile }
const ATLAS_URLS = { foods: foodsWebp as string, foes: foesWebp as string, fx: fxWebp as string }

const WORLD_SVGS = import.meta.glob('../assets/worlds/*/*.svg', { eager: true, query: '?url', import: 'default' }) as Record<string, string>
const SHARED_SVGS = import.meta.glob('../assets/worlds/*.svg', { eager: true, query: '?url', import: 'default' }) as Record<string, string>

export type WorldPart = 'board' | 'shelf' | 'blocked' | 'edge'
export const worldSvg = (w: WorldId, part: WorldPart | 'map'): string => WORLD_SVGS[`../assets/worlds/${w}/${part}.svg`]
export const sharedSvg = (name: 'door-slab' | 'light-beam'): string => SHARED_SVGS[`../assets/worlds/${name}.svg`]

export function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.decoding = 'async'
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error(`image: ${src}`))
    img.src = src
  })
}

export interface BattleAssets {
  foods: Atlas
  foes: Atlas
  fx: Atlas
  world: Record<WorldPart, HTMLImageElement>
  door: HTMLImageElement
  beam: HTMLImageElement
}

const atlasCache = new Map<string, Promise<Atlas>>()
function atlas(name: keyof typeof ATLAS_FILES): Promise<Atlas> {
  let p = atlasCache.get(name)
  if (!p) {
    p = loadImage(ATLAS_URLS[name]).then((img) => ({ img, scale: ATLAS_FILES[name].scale, sprites: ATLAS_FILES[name].sprites as unknown as Record<string, SpriteEntry> }))
    p.catch(() => atlasCache.delete(name))
    atlasCache.set(name, p)
  }
  return p
}

export async function loadBattleAssets(world: WorldId): Promise<BattleAssets> {
  const parts: WorldPart[] = ['board', 'shelf', 'blocked', 'edge']
  const [foods, foes, fx, door, beam, ...w] = await Promise.all([
    atlas('foods'), atlas('foes'), atlas('fx'), loadImage(sharedSvg('door-slab')), loadImage(sharedSvg('light-beam')),
    ...parts.map((p) => loadImage(worldSvg(world, p))),
  ])
  const worldImgs = Object.fromEntries(parts.map((p, i) => [p, w[i]])) as Record<WorldPart, HTMLImageElement>
  return { foods, foes, fx, door, beam, world: worldImgs }
}
