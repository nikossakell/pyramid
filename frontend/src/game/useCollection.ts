// Η συλλογή του παιδιού για τις οθόνες του παιχνιδιού: ποιες κάρτες έχει. Οι κανόνες στο economy.ts.
import { computed } from 'vue'
import { useGameStore } from '@/stores/game'
import { CARDS } from './cards'
import { ownedCards } from './economy'
import type { CardDef } from './types'

export function useCollection() {
  const game = useGameStore()
  const owned = computed<CardDef[]>(() => (game.dev.allCards ? [...CARDS] : ownedCards(game.owned)))
  const has = (id: string): boolean => owned.value.some((c) => c.id === id)
  return { all: CARDS, owned, has }
}
