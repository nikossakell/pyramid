<script setup lang="ts">
// Το πακέτο στην πόρτα του παιχνιδιού (S14): πάντα ένα κουμπί. Ενεργό όταν περιμένει πακέτο· αλλιώς ανενεργό, με χρόνο ως το επόμενο.
// Ο χρόνος έρχεται από τον server (GET /game/state, next_pack_at) και μετρά με το ρολόι του (appNow). Όταν μηδενίσει, ξαναρωτά τον
// server. Λέει μόνο πότε έρχεται κάτι καινούριο: τίποτα δεν λήγει και τίποτα δεν χάνεται.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import PackWrapper from './PackWrapper.vue'
import { useGameStore } from '@/stores/game'
import { useMealsStore } from '@/stores/meals'
import { appNow } from '@/lib/dates'
import { GAME } from '@/lib/copy'

const emit = defineEmits<{ open: [] }>()
const RETRY_MS = 30_000
const game = useGameStore()
const meals = useMealsStore()

const ready = computed(() => meals.unopenedCards > 0)
const now = ref(appNow().getTime())
const left = computed<number | null>(() => {
  const at = Date.parse(game.nextPackAt ?? '')
  return Number.isNaN(at) ? null : Math.max(0, Math.ceil((at - now.value) / 1000))
})
const two = (n: number): string => String(n).padStart(2, '0')
const clock = computed(() => (left.value === null ? '' : [Math.floor(left.value / 3600), Math.floor(left.value / 60) % 60, left.value % 60].map(two).join(':')))

let asked = -Infinity
let timer: ReturnType<typeof setInterval> | undefined
function tick(): void {
  now.value = appNow().getTime()
  if (left.value === 0 && !ready.value && !game.loading && now.value - asked >= RETRY_MS) {
    asked = now.value
    void game.refresh()
  }
}
onMounted(() => { tick(); timer = setInterval(tick, 1000) })
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <section class="pp" :class="{ 'pp--ready': ready }" aria-labelledby="pp-h" data-pack-panel>
    <PackWrapper class="bag" :open="!ready" :empty="!ready" />
    <div class="txt">
      <h2 id="pp-h" class="h">{{ ready ? GAME.pack.arrived : meals.cardToday ? GAME.pack.opened : GAME.pack.none }}</h2>
      <p v-if="!ready && left" id="pp-next" class="next"><span>{{ GAME.pack.next_in }}</span> <span class="clock" role="timer" data-pack-timer>{{ clock }}</span></p>
      <p v-else-if="!ready && left === 0" id="pp-next" class="next">{{ GAME.pack.coming }}</p>
      <button type="button" class="open pressable" :disabled="!ready" :aria-describedby="!ready && left !== null ? 'pp-next' : undefined" data-pack-button @click="emit('open')">{{ GAME.pack.open_pack }}</button>
    </div>
  </section>
</template>

<style scoped>
.pp { display: flex; align-items: center; gap: 16px; border-radius: 18px; background: #fff; color: #0b1230; padding: 14px 16px; }
.bag { width: 74px; flex: none; }
.txt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.h { margin: 0; font-family: var(--font-display); font-weight: 900; font-size: calc(24px * var(--text-scale)); line-height: 1.05; }
.next { margin: 0; font-weight: 600; font-size: calc(15px * var(--text-scale)); line-height: 1.3; color: #3c4663; }
.clock { font-weight: 800; color: #0b1230; font-variant-numeric: tabular-nums; white-space: nowrap; }
.open { margin-top: 4px; min-height: 50px; padding: 0 14px; border: 0; border-radius: 14px; background: var(--color-primary); color: var(--color-on-primary); font-family: var(--font-display); font-weight: 900; font-size: calc(22px * var(--text-scale)); line-height: 1.05; }
.open:disabled { background: #dde3ee; color: #56607c; cursor: not-allowed; }
</style>
