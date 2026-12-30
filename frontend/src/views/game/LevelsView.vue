<script setup lang="ts">
// Επιλογή πίστας (/cards/levels): τρεις ισάξιοι κόσμοι σε καρτέλες, Μέρα → Νύχτα → Κατάψυξη, 28 πίστες ο καθένας, πάνω στον
// χάρτη του. Κάθε ανοιχτή πίστα παίζεται, ακόμα κι αν η προηγούμενη δεν κερδήθηκε, και κρατά τα 0–3 καπάκια της.
// Κλειδωμένη: λουκέτο και «Ανοίγει με την επόμενη καταγραφή». Καμία αντίστροφη μέτρηση, καμία αναφορά σε χαμένες μέρες.
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ManualButton from '@/components/game/ManualButton.vue'
import GameManual from '@/components/game/GameManual.vue'
import { useGameStore } from '@/stores/game'
import { level, LEVELS, PER_WORLD, WORLDS } from '@/game/levels'
import { mapArt, uiArt } from '@/game/art'
import type { LevelDef, WorldId } from '@/game/types'
import { GAME, fill } from '@/lib/copy'

const router = useRouter()
const game = useGameStore()
const open = computed(() => game.levelsOpen)
const note = ref('')
const world = ref<WorldId>(level(open.value).world)

const ICON = { day: 'world-day', night: 'world-night', freezer: 'world-freezer' } as const
const levels = computed<LevelDef[]>(() => LEVELS.filter((l) => l.world === world.value))
const openIn = (w: WorldId): number => LEVELS.filter((l) => l.world === w && l.level <= open.value).length
const lids = (l: LevelDef): number => game.local.lids[String(l.level)] ?? 0
const label = (l: LevelDef): string => (l.level <= open.value ? `${l.name_el}. ${fill(GAME.levels.lids, { n: lids(l) })}` : `${l.name_el}. ${GAME.levels.locked}`)

function pick(w: WorldId): void { world.value = w; note.value = '' }
/** Καρτέλες (tablist): ένα tab stop, βελάκια για αλλαγή. */
function onTabKey(e: KeyboardEvent): void {
  const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
  if (!step) return
  e.preventDefault()
  const list = e.currentTarget as HTMLElement
  pick(WORLDS[(WORLDS.indexOf(world.value) + step + WORLDS.length) % WORLDS.length])
  void nextTick(() => list.querySelector<HTMLElement>('[aria-selected="true"]')?.focus())
}
function go(l: LevelDef): void {
  if (l.level > open.value) { note.value = openIn(world.value) ? GAME.levels.locked : GAME.levels.world_locked[world.value]; return }
  void router.push({ name: 'cards-play', params: { level: l.level } })
}
onMounted(() => { if (navigator.onLine) void game.refresh() })
</script>

<template>
  <div class="screen lv-screen">
    <header class="bar">
      <button type="button" class="ibtn pressable" aria-label="Πίσω" @click="router.push({ name: 'cards' })">
        <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" /></svg>
      </button>
      <h1 class="h">{{ GAME.levels.title }}</h1>
      <ManualButton />
    </header>
    <main class="lv-body">
      <section class="fridge" :class="`fridge--${world}`">
        <div class="tabs" role="tablist" :aria-label="GAME.levels.title" @keydown="onTabKey">
          <span class="thumb" aria-hidden="true" :style="{ transform: `translateX(calc(${WORLDS.indexOf(world)} * (100% + 4px)))` }" />
          <button v-for="w in WORLDS" :id="`tab-${w}`" :key="w" type="button" role="tab" class="tab pressable" :aria-selected="world === w" aria-controls="world-panel" :tabindex="world === w ? 0 : -1" @click="pick(w)">
            <img :src="uiArt(openIn(w) ? ICON[w] : 'lock')" alt="" width="26" height="26" />{{ GAME.levels.worlds[w] }}
          </button>
        </div>
        <div id="world-panel" :key="world" class="comp" role="tabpanel" :aria-labelledby="`tab-${world}`" :style="{ backgroundImage: `url(${mapArt(world)})` }">
          <p class="count">{{ openIn(world) ? fill(GAME.levels.count, { n: openIn(world), max: PER_WORLD }) : GAME.levels.world_locked[world] }}</p>
          <ol class="grid">
            <li v-for="(l, i) in levels" :key="l.level">
              <button type="button" class="lvl pressable" :class="{ 'lvl--locked': l.level > open }" :aria-label="label(l)" @click="go(l)">
                <template v-if="l.level <= open">
                  <span class="n" aria-hidden="true">{{ i + 1 }}</span>
                  <span class="lids" aria-hidden="true"><img v-for="k in 3" :key="k" :src="uiArt(k <= lids(l) ? 'lid' : 'lid-empty')" alt="" width="16" height="14" /></span>
                </template>
                <img v-else :src="uiArt('lock')" alt="" width="24" height="24" />
              </button>
            </li>
          </ol>
        </div>
      </section>
      <p class="note" role="status">{{ note }}</p>
    </main>
    <GameManual />
  </div>
</template>

<style scoped>
.lv-screen { background: var(--color-bg); }
.bar { display: flex; align-items: center; gap: 10px; padding: calc(10px + var(--safe-top)) 12px 6px; max-width: 1000px; width: 100%; margin: 0 auto; box-sizing: border-box; }
.h { flex: 1; margin: 0; font-family: var(--font-display); font-weight: 900; font-size: calc(30px * var(--text-scale)); line-height: 1; }
.ibtn { width: 44px; height: 44px; flex: none; border-radius: 12px; border: 3px solid currentColor; background: transparent; color: inherit; display: grid; place-items: center; padding: 0; }
.lv-body { flex: 1; overflow-y: auto; padding: 6px 12px calc(20px + var(--safe-bottom)); display: flex; flex-direction: column; gap: 14px; max-width: 1000px; width: 100%; margin: 0 auto; box-sizing: border-box; }
.fridge { --game-focus: #0b1230; border: 3px solid #0b1230; border-radius: 20px; padding: 10px; display: flex; flex-direction: column; gap: 10px; background: #d9e2ec; color: #0b1230; }
.fridge--freezer { background: #bcd7ea; }
.fridge { transition: background-color var(--motion-sheet) ease; }
.tabs { position: relative; display: flex; gap: 4px; background: rgba(11, 18, 48, 0.12); border-radius: 14px; padding: 4px; }
.tab { flex: 1 1 0; min-width: 0; min-height: 56px; border: 0; border-radius: 10px; background: transparent; color: #0b1230; font-weight: 800; font-size: min(calc(15px * var(--text-scale)), 4.4vw); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; padding: 4px 2px; }
@media (min-width: 600px) { .tab { flex-direction: row; gap: 8px; font-size: calc(17px * var(--text-scale)); } }
/* Το λευκό φόντο της επιλεγμένης καρτέλας είναι ένα στοιχείο που γλιστρά */
.tab { position: relative; }
.thumb { position: absolute; left: 4px; top: 4px; bottom: 4px; width: calc((100% - 16px) / 3); border-radius: 10px; background: #fff; box-shadow: 0 2px 0 rgba(11, 18, 48, 0.25); transition: transform var(--motion-sheet) var(--ease-sheet); }
.comp { animation: comp-in var(--motion-sheet) var(--ease-out); }
@keyframes comp-in { from { opacity: 0.25; transform: translateY(6px); } }
.comp { border-radius: 14px; background-size: cover; background-position: center; padding: 10px; display: flex; flex-direction: column; gap: 10px; }
.count { margin: 0; align-self: flex-start; background: #fff; border-radius: 8px; padding: 4px 10px; font-weight: 700; font-size: calc(15px * var(--text-scale)); line-height: 1.35; font-variant-numeric: tabular-nums; }
.grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
@media (min-width: 600px) { .grid { grid-template-columns: repeat(7, minmax(0, 1fr)); } }
.lvl { width: 100%; min-height: 64px; border: 3px solid #0b1230; border-radius: 12px; background: #fff; color: #0b1230; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; padding: 4px; }
.lvl--locked { background: rgba(255, 255, 255, 0.55); border-style: dashed; }
.n { font-family: var(--font-display); font-weight: 900; font-size: calc(24px * var(--text-scale)); line-height: 1; }
.lids { display: flex; gap: 2px; }
.note { margin: 0; min-height: 22px; text-align: center; font-weight: 700; }
button:focus-visible { outline: 3px solid var(--game-focus, var(--color-text)); outline-offset: 2px; }
</style>
