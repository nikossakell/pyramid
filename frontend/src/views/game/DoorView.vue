<script setup lang="ts">
// S14 Κάρτες: η αρχική του παιχνιδιού. Τίτλος, το πακέτο της ημέρας με το κουμπί του (PackPanel), τι μετρά ως τώρα για το αυριανό, «Παίξε» και
// «Οι κάρτες μου», και σε τέσσερα βήματα πώς παίζεται. Οι κάρτες έρχονται ΜΟΝΟ από τα πακέτα (backend/rule_engine/card_rules.py).
// Το M03 (PackOpener) ανοίγει μόνο με το κουμπί.
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'
import AppFooter from '@/components/ui/AppFooter.vue'
import ManualButton from '@/components/game/ManualButton.vue'
import GameManual from '@/components/game/GameManual.vue'
import PackOpener from '@/components/game/PackOpener.vue'
import PackPanel from '@/components/game/PackPanel.vue'
import { useGameStore } from '@/stores/game'
import { useMealsStore } from '@/stores/meals'
import { useUiStore } from '@/stores/ui'
import { MAX_GROUPS, MAX_MEALS } from '@/game/economy'
import { manualOpen } from '@/game/manual'
import { uiArt } from '@/game/art'
import { GAME, fill } from '@/lib/copy'
import { precacheGame } from '@/lib/gameOffline'

const router = useRouter()
const game = useGameStore()
const meals = useMealsStore()
const ui = useUiStore()
const packOpen = ref(false)
const packs = ref(game.unopened)

const meter = computed(() => [
  { key: 'meals', label: GAME.door.meals, n: Math.min(MAX_MEALS, game.today?.meals ?? 0), max: MAX_MEALS },
  { key: 'groups', label: GAME.door.groups, n: Math.min(MAX_GROUPS, game.today?.groups ?? 0), max: MAX_GROUPS },
])
const tomorrow = computed(() => {
  if (game.complete) return GAME.door.complete_text
  const t = game.today
  if (!t) return ui.online ? '' : GAME.door.tomorrow_offline
  return t.meals === 0 ? GAME.door.tomorrow_none : t.meals >= MAX_MEALS && t.groups >= MAX_GROUPS ? GAME.door.tomorrow_full : GAME.door.tomorrow_some
})

function showPack(): void {
  if (!game.unopened.length) return
  packs.value = game.unopened
  packOpen.value = true
}
onMounted(() => { precacheGame(); void game.refresh() })
</script>

<template>
  <div class="screen door-screen">
    <TopBar title="Κάρτες" />
    <main class="screen__body door-body">
      <div class="hub">
        <div class="top">
          <img class="title" :src="uiArt('title-stacked')" alt="Fridge Fight" width="240" height="150" draggable="false" />
          <ManualButton />
        </div>
        <PackPanel v-if="!game.complete || meals.unopenedCards > 0" @open="showPack" />
        <section class="tomorrow" aria-labelledby="tomorrow-h">
          <h2 id="tomorrow-h" class="tm-h">{{ game.complete ? GAME.door.complete : GAME.door.tomorrow }}</h2>
          <div v-for="m in game.complete ? [] : meter" :key="m.key" class="meter" role="img" :aria-label="fill(GAME.door.meter, { label: m.label, n: m.n, max: m.max })" :data-meter="m.key">
            <span class="ml">{{ m.label }}</span>
            <span class="dots"><i v-for="k in m.max" :key="k" :class="{ on: k <= m.n }" /></span>
          </div>
          <p class="tm-t">{{ tomorrow }}</p>
        </section>
        <div class="actions">
          <button type="button" class="play pressable" :class="{ 'play--second': meals.unopenedCards > 0 }" @click="router.push({ name: 'cards-levels' })"><img :src="uiArt('play')" alt="" width="20" height="20" draggable="false" />{{ GAME.door.play }}</button>
          <button type="button" class="mine pressable" @click="router.push({ name: 'cards-mine' })">{{ GAME.door.my_cards }}</button>
        </div>
      </div>
      <section class="howto" aria-labelledby="howto-h">
        <h2 id="howto-h" class="t-title">{{ GAME.door.howto }}</h2>
        <ol>
          <li v-for="(t, k) in GAME.door.steps" :key="k"><span class="num" aria-hidden="true">{{ k + 1 }}</span><span>{{ t }}</span></li>
        </ol>
        <p class="keep">{{ GAME.door.howto_note }}</p>
        <button type="button" class="more pressable" @click="manualOpen = true">{{ GAME.door.more }}</button>
      </section>
    </main>
    <AppFooter />
    <BottomNav active="cards" :badge="meals.unopenedCards > 0" />
    <PackOpener :open="packOpen" :packs="packs" @close="packOpen = false" />
    <GameManual />
  </div>
</template>

<style scoped>
.door-body { gap: 14px; padding-top: 14px; }
.hub { --game-focus: #0b1230; border-radius: 22px; background: #dfe7f2; color: #0b1230; padding: 18px; display: flex; flex-direction: column; gap: 14px; }
[data-theme='dark'] .hub { background: #c4d1e0; }
.hub button:focus-visible { outline: 3px solid var(--game-focus); outline-offset: 2px; }
.top { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.title { width: min(240px, 70%); height: auto; }
.tomorrow { display: flex; flex-direction: column; gap: 8px; }
.tm-h { margin: 0; font-family: var(--font-display); font-weight: 900; font-size: calc(22px * var(--text-scale)); line-height: 1.1; }
.meter { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.ml { font-weight: 700; font-size: calc(15px * var(--text-scale)); }
.dots { display: flex; gap: 5px; }
.dots i { width: 20px; height: 20px; border-radius: 6px; border: 3px solid #0b1230; box-sizing: border-box; background: #fff; }
.dots i.on { background: var(--color-primary); }
.tm-t { margin: 0; min-height: 2.7em; font-size: calc(15px * var(--text-scale)); line-height: 1.35; font-weight: 500; }
.actions { display: flex; flex-direction: column; gap: 10px; }
.play, .mine { min-height: 56px; border-radius: 14px; font-family: var(--font-display); font-weight: 900; font-size: calc(26px * var(--text-scale)); display: flex; align-items: center; justify-content: center; gap: 8px; }
.play { border: 0; background: var(--color-primary); color: var(--color-on-primary); }
.play img { filter: brightness(0); }
/* Μία πορτοκαλί ενέργεια τη φορά: όσο περιμένει πακέτο, πορτοκαλί είναι το κουμπί του */
.play--second { background: #0b1230; color: #fff; }
.play--second img { filter: brightness(0) invert(1); }
.mine { border: 3px solid #0b1230; background: #fff; color: #0b1230; }
.howto { border-radius: 16px; background: var(--color-surface); padding: 16px; display: flex; flex-direction: column; gap: 10px; }
.howto .t-title { font-size: calc(22px * var(--text-scale)); margin: 0; }
.howto ol { display: flex; flex-direction: column; gap: 12px; }
.howto li { display: flex; align-items: flex-start; gap: 12px; font-weight: 500; font-size: calc(16px * var(--text-scale)); line-height: 1.4; }
.num { width: 26px; height: 26px; flex: none; border-radius: 8px; background: var(--color-text); color: var(--color-bg); display: grid; place-items: center; font-weight: 800; font-size: calc(15px * var(--text-scale)); font-variant-numeric: tabular-nums; }
.keep { margin: 0; font-weight: 700; font-size: calc(15px * var(--text-scale)); line-height: 1.4; }
.more { min-height: 48px; border-radius: 12px; border: 2px solid var(--color-text); background: transparent; color: var(--color-text); font-weight: 700; font-size: calc(16px * var(--text-scale)); }
@media (min-width: 760px) {
  .door-body { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: start; }
}
@media (min-width: 1024px) {
  .door-body { max-width: 1000px; margin-inline: auto; width: 100%; padding-top: 32px; }
}
</style>
