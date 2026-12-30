<script setup lang="ts">
// M03 Το πακέτο της ημέρας (2026-12-25): ένα σακουλάκι τροφίμων με φερμουάρ (PackWrapper). Ένα σακουλάκι για όσα πακέτα δεν άνοιξαν, ώστε
// όποιο παιδί λείψει να μη βρει μια σειρά από άδεια. «Άνοιξέ το» → τα πακέτα σώζονται ΠΡΩΤΑ ως εκκρεμή στο stores/game (οι
// κάρτες μετρούν ακόμα κι αν η εφαρμογή κλείσει στη μέση), μετά POST /cards/{id}/open. Οι κάρτες βγαίνουν μία μία.
// Άδειο: «Έλα πάλι αύριο», χωρίς σχόλιο για το τι κατέγραψε ή δεν κατέγραψε το παιδί. Κλείνει οποιαδήποτε στιγμή.
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import CardTile from './CardTile.vue'
import PackWrapper from './PackWrapper.vue'
import type { Card } from '@/api/cards'
import { useGameStore } from '@/stores/game'
import { useUiStore } from '@/stores/ui'
import { newCards } from '@/game/economy'
import type { CardDef } from '@/game/types'
import { cardArt } from '@/game/art'
import * as sound from '@/game/sound'
import { GAME, fill } from '@/lib/copy'

const props = defineProps<{ open: boolean; packs: Card[] }>()
const emit = defineEmits<{ close: [] }>()
const game = useGameStore()
const ui = useUiStore()

const step = ref<'closed' | 'tear' | 'card' | 'empty'>('closed')
const list = ref<CardDef[]>([])
const at = ref(0)
const flipped = ref(false)
const goBtn = ref<HTMLButtonElement | null>(null)
let timers: ReturnType<typeof setTimeout>[] = []

const now = computed<CardDef | null>(() => (step.value === 'card' ? list.value[at.value] ?? null : null))
const title = computed(() => (step.value === 'empty' ? GAME.pack.empty : GAME.pack.title))
const last = computed(() => at.value >= list.value.length - 1)
const pending = computed(() => game.local.pending.length > 0 && !game.flushing && (step.value === 'card' || step.value === 'empty'))

function later(ms: number, f: () => void): void { timers.push(setTimeout(f, ui.reduceMotion ? 0 : ms)) }
function stop(): void { timers.forEach(clearTimeout); timers = [] }

function tear(): void {
  if (step.value !== 'closed') return
  const packs = props.packs.slice().sort((a, b) => a.day.localeCompare(b.day))
  list.value = newCards(game.owned, packs.flatMap((p) => p.cards))
  sound.setMuted(game.local.mute)
  sound.unlock()
  void game.openPacks(packs)                              // σώζει τα εκκρεμή συγχρόνως, μετά στέλνει
  step.value = 'tear'
  later(420, () => sound.play('whoosh'))
  later(950, () => { if (list.value.length) show(0); else { step.value = 'empty'; focusGo() } })
}
function show(i: number): void {
  at.value = i
  flipped.value = false
  step.value = 'card'
  later(380, () => { flipped.value = true; sound.play('up') })
  focusGo()
}
function next(): void { if (last.value) close(); else { stop(); show(at.value + 1) } }
/** Το κουμπί που πατήθηκε φεύγει: η εστίαση πάει στο επόμενο. */
function focusGo(): void { void nextTick(() => goBtn.value?.focus({ preventScroll: true })) }
function close(): void {
  stop()
  step.value = 'closed'
  list.value = []
  at.value = 0
  emit('close')
}
onBeforeUnmount(stop)
</script>

<template>
  <BottomSheet :open="open" close-button labelled-by="pack-title" @close="close">
    <div class="pack">
      <h2 id="pack-title" class="t">{{ title }}</h2>
      <div class="stage" :class="`stage--${step}`" :data-pack-step="step">
        <!-- Ένα στοιχείο σε όλα τα βήματα, ώστε το φερμουάρ να ανοίγει με κίνηση -->
        <button v-if="step !== 'card'" type="button" class="bag" :class="{ 'bag--idle pressable': step === 'closed' }" :disabled="step !== 'closed'" :aria-label="GAME.pack.open" @click="tear">
          <PackWrapper :open="step !== 'closed'" :shake="step === 'tear'" :empty="step === 'empty'" />
        </button>
        <template v-else-if="now">
          <span class="rays" aria-hidden="true" :class="[`rays--t${now.set}`, { 'rays--on': flipped }]" />
          <div :key="at" class="flip" :class="{ 'flip--on': flipped }">
            <img class="side back" :src="cardArt('back')" alt="" width="120" height="160" />
            <div class="side front" :aria-hidden="!flipped" data-pack-card><CardTile :card="now" size="lg" /></div>
          </div>
        </template>
      </div>

      <div class="say" aria-live="polite">
        <template v-if="step === 'card' && now && flipped">
          <p class="verdict">{{ GAME.pack.new_card[now.set] }}</p>
          <p class="sub"><b class="visually-hidden">{{ now.name_el }}. </b>{{ now.effect_el }}</p>
        </template>
        <template v-else-if="step === 'empty'">
          <p class="sub">{{ GAME.pack.empty_text }}</p>
          <p class="sub muted">{{ GAME.pack.empty_hint }}</p>
        </template>
        <p v-if="pending" class="sub muted">{{ GAME.pack.retry }}</p>
      </div>

      <p v-if="step !== 'empty'" class="count">{{ step === 'card' && list.length > 1 ? fill(GAME.pack.count, { i: at + 1, n: list.length }) : '' }}</p>
      <button v-if="step === 'closed'" type="button" class="go pressable" data-pack-open @click="tear">{{ GAME.pack.open }}</button>
      <button v-else-if="step === 'card'" ref="goBtn" type="button" class="go pressable" data-pack-next @click="next">{{ last ? GAME.pack.done : GAME.pack.next }}</button>
      <button v-else-if="step === 'empty'" ref="goBtn" type="button" class="go pressable" data-pack-done @click="close">{{ GAME.pack.close }}</button>
      <span v-else class="go go--ghost" aria-hidden="true" />
    </div>
  </BottomSheet>
</template>

<style scoped>
.pack { display: flex; flex-direction: column; align-items: center; gap: 12px; padding-bottom: 8px; }
.t { align-self: stretch; margin: -56px 52px 0 0; min-height: 44px; display: flex; align-items: center; font-family: var(--font-display); font-weight: 900; font-size: calc(30px * var(--text-scale)); line-height: 1.05; }
/* Χωρίς overflow ή clip-path: με κίνηση μέσα σε στρογγυλή περικοπή, το Chromium έβαφε μαύρες τις γωνίες του φύλλου */
.stage { position: relative; width: 100%; height: 292px; border-radius: 20px; background: #14204f; display: grid; place-items: center; perspective: 900px; }
.bag { width: 190px; padding: 0; border: 0; background: none; display: block; }
.bag:focus-visible { outline: 3px solid #7fc8ff; outline-offset: 4px; border-radius: 12px; }
/* Η βαθμίδα της κάρτας δίνει το χρώμα στις ακτίνες */
.rays--t1 { --ray: rgba(110, 214, 160, 0.42); }
.rays--t2 { --ray: rgba(108, 172, 255, 0.5); }
.rays--t3 { --ray: rgba(158, 124, 255, 0.62); }
.bag--idle { animation: float 2.6s ease-in-out infinite alternate; }
@keyframes float { from { transform: translateY(3px); } to { transform: translateY(-4px); } }
.rays { position: absolute; inset: 0; border-radius: 20px; background: repeating-conic-gradient(var(--ray, rgba(127, 200, 255, 0.3)) 0 12deg, transparent 12deg 30deg); opacity: 0; transform: scale(0.6); -webkit-mask-image: radial-gradient(circle farthest-corner, #000 30%, transparent 100%); mask-image: radial-gradient(circle farthest-corner, #000 30%, transparent 100%); }
.rays--on { opacity: 1; transform: scale(1); transition: opacity 260ms ease, transform 500ms cubic-bezier(0.2, 0.8, 0.3, 1); }
.flip { position: relative; width: 176px; height: 236px; transform-style: preserve-3d; animation: rise 380ms cubic-bezier(0.23, 1, 0.32, 1) both; }
@keyframes rise { from { transform: translateY(70px) scale(0.55); opacity: 0; } to { transform: none; opacity: 1; } }
.side { position: absolute; inset: 0; width: 100%; height: 100%; backface-visibility: hidden; -webkit-backface-visibility: hidden; transition: transform 420ms cubic-bezier(0.3, 0.7, 0.3, 1); }
.back { border-radius: 18px; }
.front { transform: rotateY(-180deg); }
.front > * { height: 100%; box-sizing: border-box; justify-content: center; }
.flip--on .back { transform: rotateY(180deg); }
.flip--on .front { transform: none; }
.say { min-height: 88px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; text-align: center; }
.say p, .count { margin: 0; }
.verdict { font-family: var(--font-display); font-weight: 900; font-size: calc(25px * var(--text-scale)); line-height: 1.1; }
.sub { font-size: calc(16px * var(--text-scale)); line-height: 1.4; text-wrap: balance; }
.muted, .count { color: var(--color-text-muted); }
.count { min-height: 20px; font-size: calc(14px * var(--text-scale)); font-weight: 600; font-variant-numeric: tabular-nums; }
.go { width: 100%; min-height: 54px; border-radius: 14px; border: 0; background: var(--color-primary); color: var(--color-on-primary); font-family: var(--font-display); font-weight: 900; font-size: calc(24px * var(--text-scale)); }
.go:focus-visible { outline: 3px solid var(--color-text); outline-offset: 2px; }
.go--ghost { background: transparent; }
[data-motion='reduce'] .bag, [data-motion='reduce'] .flip { animation: none; }
[data-motion='reduce'] .side, [data-motion='reduce'] .rays { transition: none; }
@media (prefers-reduced-motion: reduce) { .bag, .flip { animation: none; } .side, .rays { transition: none; } }
/* Χαμηλή οθόνη: όλο το φύλλο χωρίς κύλιση, με τον τίτλο και το κουμπί ορατά */
@media (max-height: 700px) {
  .pack { gap: 8px; }
  .stage { height: 244px; }
  .bag { width: 156px; }
  .flip { width: 158px; height: 212px; }
  .count:empty { display: none; }
}
</style>
