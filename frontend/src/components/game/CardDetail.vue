<script setup lang="ts">
// Λεπτομέρειες κάρτας: τι κάνει και πόσο κοστίζει. Κάθε φαγητό έχει πάντα τις ίδιες ιδιότητες.
import BottomSheet from '@/components/ui/BottomSheet.vue'
import CardTile from './CardTile.vue'
import TierMark from './TierMark.vue'
import type { CardDef } from '@/game/types'
import { GAME, fill } from '@/lib/copy'

defineProps<{ card: CardDef | null }>()
const emit = defineEmits<{ close: [] }>()
</script>

<template>
  <BottomSheet :open="!!card" close-button :title="card?.name_el" @close="emit('close')">
    <div v-if="card" class="cd">
      <div class="row">
        <CardTile :card="card" class="tile" />
        <div class="txt">
          <p class="eff">{{ card.effect_el }}</p>
          <p v-if="card.set" class="ti"><TierMark :tier="card.set" :label="GAME.cards.tier[card.set]" /></p>
          <p class="st">{{ fill(GAME.cards.stats, { cost: card.cost }) }}</p>
        </div>
      </div>
    </div>
  </BottomSheet>
</template>

<style scoped>
.cd { display: flex; flex-direction: column; gap: 14px; padding-bottom: 6px; }
.row { display: flex; gap: 14px; align-items: flex-start; }
.tile { width: 120px; flex: none; }
.txt { display: flex; flex-direction: column; gap: 8px; }
.eff { margin: 0; font-weight: 700; font-size: calc(17px * var(--text-scale)); line-height: 1.35; }
.ti { margin: 0; }
.st { margin: 0; font-size: calc(15px * var(--text-scale)); color: var(--color-text-muted); line-height: 1.35; }
</style>
