// Εικόνες των οθονών του παιχνιδιού (Vue, όχι canvas): κάρτες, εικονίδια UI, χάρτες κόσμων, ο Ταπ στα φύλλα τέλους.
// Μόνο URLs από το bundle (Vite)· κανένα εξωτερικό αίτημα. Δεν εισάγει τη μηχανή ή τον renderer.
import type { WorldId } from './types'

const CARDS = import.meta.glob('./assets/cards/*.svg', { eager: true, query: '?url', import: 'default' }) as Record<string, string>
const UI = import.meta.glob('./assets/ui/*.svg', { eager: true, query: '?url', import: 'default' }) as Record<string, string>
const MAPS = import.meta.glob('./assets/worlds/*/map.svg', { eager: true, query: '?url', import: 'default' }) as Record<string, string>
const FOES = import.meta.glob(['./assets/foes/*/walk-1.svg', './assets/foes/*/s1-walk-1.svg'], { eager: true, query: '?url', import: 'default' }) as Record<string, string>
const TAP = import.meta.glob('./assets/tap/tap/{happy,dizzy}.svg', { eager: true, query: '?url', import: 'default' }) as Record<string, string>

export const cardArt = (id: string): string => CARDS[`./assets/cards/${id}.svg`] ?? CARDS['./assets/cards/back.svg']
export const foeArt = (id: string): string => FOES[`./assets/foes/${id}/walk-1.svg`] ?? FOES[`./assets/foes/${id}/s1-walk-1.svg`]
export const hasCardArt = (id: string): boolean => `./assets/cards/${id}.svg` in CARDS

export type UiIcon = 'melt' | 'lid-empty' | 'ice-bag' | 'world-freezer' | 'lock' | 'world-night' | 'title-line'
  | 'title-stacked' | 'ice' | 'world-day' | 'ice-tray' | 'pause' | 'finger' | 'lid' | 'ice-tray-full' | 'play' | 'ice-bag-open'
  | 'sound-off' | 'sound-on'
export const uiArt = (name: UiIcon): string => UI[`./assets/ui/${name}.svg`]
export const mapArt = (w: WorldId): string => MAPS[`./assets/worlds/${w}/map.svg`]
/** Ο Ταπ στο φύλλο νίκης / ήττας. Ποτέ σε οθόνη βοήθειας (κανόνας 9): η BattleView τον κρύβει όσο είναι ανοιχτή η Βοήθεια. */
export const tapArt = (face: 'happy' | 'dizzy'): string => TAP[`./assets/tap/tap/${face}.svg`]
