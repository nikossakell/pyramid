<script setup lang="ts">
// Κάρτα του Fridge Fight: σχέδιο (cards/<id>.svg), όνομα, κόστος σε παγάκια, και το πλαίσιο της βαθμίδας της (cards.json set).
// Κλειδωμένη: μόνο λουκέτο και το χρώμα της βαθμίδας, χωρίς όνομα ή σιλουέτα: ποια κάρτα θα βγει από το πακέτο δεν το ξέρει κανείς.
import { cardArt, uiArt } from '@/game/art'
import type { CardDef } from '@/game/types'
import { GAME } from '@/lib/copy'
import TierMark from './TierMark.vue'

withDefaults(defineProps<{ card?: CardDef | null; state?: 'owned' | 'locked'; size?: 'lg' | 'md' | 'sm'; selected?: boolean; tier?: CardDef['set'] }>(),
  { card: null, state: 'owned', size: 'md', selected: false, tier: 0 })
</script>

<template>
  <div class="tile" :class="[`tile--${state}`, `tile--${size}`, `tile--t${card?.set ?? tier}`, { 'tile--on': selected }]">
    <template v-if="state === 'locked'">
      <img class="lock" :src="uiArt('lock')" alt="" width="34" height="34" />
      <span class="visually-hidden">{{ GAME.door.locked_card }}</span>
    </template>
    <template v-else-if="card">
      <span class="art">
        <img :src="cardArt(card.id)" alt="" width="120" height="120" />
        <TierMark class="tm" :tier="card.set" />
      </span>
      <span class="name">{{ card.name_el }}</span>
      <span class="cost"><img :src="uiArt('ice')" alt="" width="14" height="14" />{{ card.cost }}</span>
    </template>
  </div>
</template>

<style scoped>
.tile { transition: border-color var(--motion) ease, box-shadow var(--motion) ease; }
.tile { position: relative; border-radius: 14px; background: var(--color-bg); border: 3px solid var(--color-text); display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 8px 6px 9px; color: var(--color-text); min-width: 0; height: 100%; box-sizing: border-box; }
/* Βαθμίδες: χρώμα στο πλαίσιο, ίδιο με το φόντο του σχεδίου και τους ρόμβους */
.tile--t1 { border-color: #2c9a68; }
.tile--t2 { border-color: #3f82e8; }
.tile--t3 { border-color: #7a55d6; }
.tile--t3.tile--owned { background: #2b1c63; color: #fff; }
.tile--on { border-color: var(--color-primary); box-shadow: 0 0 0 3px var(--color-primary); }
.tile--locked { background: var(--color-surface); border-style: dashed; justify-content: center; min-height: 140px; }
/* Το λουκέτο έχει σκούρο περίγραμμα: στο σκοτεινό θέμα θέλει πιο ανοιχτό φόντο για να φαίνεται ολόκληρο */
[data-theme='dark'] .tile--locked { background: #3a4b8a; }
.tile--t0.tile--locked { border-color: var(--color-absent); }
.tile--sm.tile--locked { min-height: 112px; }
.art { position: relative; width: 72px; height: 72px; flex: none; margin-bottom: 6px; }
.tile--sm .art { width: 56px; height: 56px; }
.tile--lg .art { width: 118px; height: 118px; margin-bottom: 10px; }
.art img { width: 100%; height: 100%; display: block; border-radius: 12px; }
.tm { position: absolute; left: 50%; bottom: -6px; transform: translateX(-50%); box-shadow: 0 0 0 2px var(--color-bg); }
.tile--t3 .tm { box-shadow: 0 0 0 2px #2b1c63; }
.tile--lg .tm { transform: translateX(-50%) scale(1.35); }
.name { font-family: var(--font-display); font-weight: 800; font-size: calc(18px * var(--text-scale)); line-height: 1.05; text-align: center; overflow-wrap: anywhere; }
.tile--sm .name { font-size: calc(16px * var(--text-scale)); }
.tile--lg .name { font-size: calc(24px * var(--text-scale)); }
.cost { display: inline-flex; align-items: center; gap: 4px; font-weight: 700; font-size: calc(14px * var(--text-scale)); font-variant-numeric: tabular-nums; margin-top: auto; }
.tile--lg .cost { margin-top: 2px; font-size: calc(17px * var(--text-scale)); }
.lock { width: 34px; height: 34px; }
</style>
