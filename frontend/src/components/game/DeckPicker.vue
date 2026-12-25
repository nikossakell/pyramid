<script setup lang="ts">
// Τράπουλα πριν από τη μάχη: έως deck_size κάρτες (ή όσες έχει το παιδί). Θυμάται την τελευταία. Χωρίς Γιαούρτι:
// προειδοποίηση, ποτέ μπλοκάρισμα. Το κουμπί «Κλείσε την πόρτα» ξεκινά τη μάχη.
import { computed, ref, watch } from 'vue'
import CardTile from './CardTile.vue'
import type { CardDef } from '@/game/types'
import { GAME, fill } from '@/lib/copy'

const props = defineProps<{ owned: CardDef[]; size: number; initial: string[] }>()
const emit = defineEmits<{ start: [deck: string[]] }>()

const need = computed(() => Math.min(props.size, props.owned.length))
function firstDeck(): string[] {
  const ids = new Set(props.owned.map((c) => c.id))
  const keep = props.initial.filter((id) => ids.has(id)).slice(0, need.value)
  for (const c of props.owned) { if (keep.length >= need.value) break; if (!keep.includes(c.id)) keep.push(c.id) }
  return keep
}
const picks = ref<string[]>(firstDeck())
watch(() => [props.owned, props.size, props.initial], () => { picks.value = firstDeck() })

function toggle(id: string): void {
  if (picks.value.includes(id)) picks.value = picks.value.filter((x) => x !== id)
  else if (picks.value.length < need.value) picks.value = [...picks.value, id]
}
const ready = computed(() => picks.value.length === need.value && need.value > 0)
const noYogurt = computed(() => ready.value && props.owned.some((c) => c.id === 'yogurt') && !picks.value.includes('yogurt'))
const title = computed(() => fill(GAME.cards.choose, { n: need.value }))
const buttonText = computed(() => (ready.value ? GAME.battle.start : fill(GAME.cards.choose_more, { n: need.value - picks.value.length })))
</script>

<template>
  <section class="picker" aria-labelledby="picker-title">
    <h2 id="picker-title" class="title">{{ title }}</h2>
    <ul class="grid">
      <li v-for="c in owned" :key="c.id">
        <button type="button" class="pick pressable" :aria-pressed="picks.includes(c.id)" :aria-label="`${c.name_el}. ${c.effect_el}`" @click="toggle(c.id)">
          <CardTile :card="c" size="sm" :selected="picks.includes(c.id)" />
        </button>
      </li>
    </ul>
    <div class="foot">
      <p class="note" aria-live="polite">{{ noYogurt ? GAME.cards.no_yogurt : '' }}</p>
      <button type="button" class="go pressable" :disabled="!ready" @click="emit('start', picks)">{{ buttonText }}</button>
    </div>
  </section>
</template>

<style scoped>
.picker { display: flex; flex-direction: column; gap: 12px; min-height: 0; flex: 1; }
.title { font-family: var(--font-display); font-weight: 900; font-size: calc(30px * var(--text-scale)); line-height: 1.05; margin: 0; }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; overflow-y: auto; min-height: 0; padding: 4px; }
@media (min-width: 600px) { .grid { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
@media (min-width: 900px) { .grid { grid-template-columns: repeat(6, minmax(0, 1fr)); } }
.pick { display: block; width: 100%; height: 100%; padding: 0; border: 0; background: none; border-radius: 16px; text-align: inherit; color: inherit; }
.pick:focus-visible { outline: 3px solid var(--color-text); outline-offset: 2px; }
.foot { display: flex; flex-direction: column; gap: 6px; }
.note { margin: 0; min-height: 20px; text-align: center; font-size: calc(15px * var(--text-scale)); font-weight: 600; }
.go { min-height: 56px; border-radius: 14px; border: 0; background: var(--color-primary); color: var(--color-on-primary); font-family: var(--font-display); font-weight: 900; font-size: calc(26px * var(--text-scale)); }
.go:disabled { background: var(--color-surface); color: var(--color-text-muted); }
</style>
