<script setup lang="ts">
// Οδηγίες του παιχνιδιού: ενότητες που ανοίγουν μία μία, και οι εχθροί των πιστών που έχουν ανοίξει. Μία φορά σε κάθε οθόνη
// του παιχνιδιού· ανοίγει από το ManualButton. Τα όρια γευμάτων / ομάδων είναι του backend/rule_engine/card_rules.py.
import { computed, onBeforeUnmount } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import { manualOpen } from '@/game/manual'
import { MAX_GROUPS, MAX_MEALS, SET_OPENS_AT } from '@/game/economy'
import { LEVELS } from '@/game/levels'
import { FOES } from '@/game/foes'
import { foeArt } from '@/game/art'
import { useGameStore } from '@/stores/game'
import { GAME, fill } from '@/lib/copy'

const game = useGameStore()
const text = (s: string): string => fill(s, { meals: MAX_MEALS, groups: MAX_GROUPS, rare: SET_OPENS_AT[1], epic: SET_OPENS_AT[2] })
const foes = computed(() => {
  const seen = new Set(LEVELS.filter((l) => l.level <= game.levelsOpen).flatMap((l) => l.waves.map(([, id]) => id)))
  return FOES.filter((f) => seen.has(f.id))
})
onBeforeUnmount(() => { manualOpen.value = false })
</script>

<template>
  <BottomSheet :open="manualOpen" close-button :title="GAME.manual.title" @close="manualOpen = false">
    <div class="man" data-game-manual>
      <details v-for="(s, i) in GAME.manual.sections" :key="s.id" class="sec" :open="i === 0">
        <summary>{{ s.title }}</summary>
        <ul><li v-for="(t, k) in s.items" :key="k">{{ text(t) }}</li></ul>
      </details>
      <details v-if="foes.length" class="sec">
        <summary>{{ GAME.manual.foes }}</summary>
        <ul class="foes">
          <li v-for="f in foes" :key="f.id" class="foe" data-foe>
            <img :src="foeArt(f.id)" alt="" width="52" height="52" loading="lazy" />
            <div><b>{{ f.name_el }}</b><p>{{ f.about_el }}</p><p class="tip">{{ fill(GAME.manual.tip, { text: f.tip_el }) }}</p></div>
          </li>
        </ul>
      </details>
    </div>
  </BottomSheet>
</template>

<style scoped>
.man { display: flex; flex-direction: column; gap: 8px; }
.sec { border-radius: 14px; background: var(--color-surface); }
.sec summary { min-height: 52px; display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 0 16px; cursor: pointer; list-style: none; font-weight: 800; font-size: calc(17px * var(--text-scale)); border-radius: 14px; }
.sec summary::-webkit-details-marker { display: none; }
.sec summary::after { content: ''; width: 9px; height: 9px; flex: none; border-right: 3px solid currentColor; border-bottom: 3px solid currentColor; transform: translateY(-2px) rotate(45deg); }
.sec[open] summary::after { transform: translateY(2px) rotate(225deg); }
.sec summary:focus-visible { outline: 3px solid var(--color-text); outline-offset: 2px; }
.sec ul { display: flex; flex-direction: column; gap: 10px; padding: 2px 16px 16px; margin: 0; }
.sec li { font-size: calc(15px * var(--text-scale)); line-height: 1.45; }
.sec ul:not(.foes) li { display: list-item; list-style: disc; margin-left: 18px; }
.foe { display: flex; gap: 12px; align-items: flex-start; }
.foe img { width: 52px; height: 52px; flex: none; object-fit: contain; }
.foe b { font-size: calc(16px * var(--text-scale)); }
.foe p { margin: 2px 0 0; }
.tip { color: var(--color-text-muted); }
</style>
