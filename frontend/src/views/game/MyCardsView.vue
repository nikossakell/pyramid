<script setup lang="ts">
// Οι κάρτες μου (/cards/mine): όλες οι κάρτες με σταθερή σειρά, μία ενότητα για κάθε βαθμίδα (cards.json set). Όσες έχει το παιδί: σχέδιο, όνομα, κόστος
// → CardDetail. Οι υπόλοιπες: μόνο λουκέτο, βγαίνουν από τα πακέτα.
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ManualButton from '@/components/game/ManualButton.vue'
import GameManual from '@/components/game/GameManual.vue'
import CardTile from '@/components/game/CardTile.vue'
import TierMark from '@/components/game/TierMark.vue'
import CardDetail from '@/components/game/CardDetail.vue'
import { useGameStore } from '@/stores/game'
import { useCollection } from '@/game/useCollection'
import type { CardDef } from '@/game/types'
import { GAME, fill } from '@/lib/copy'

const router = useRouter()
const game = useGameStore()
const col = useCollection()
const openId = ref<string | null>(null)
const open = computed<CardDef | null>(() => col.all.find((c) => c.id === openId.value) ?? null)

const TIERS = ([0, 1, 2, 3] as const).map((t) => ({ t, cards: col.all.filter((c) => c.set === t) }))
const got = (cards: readonly CardDef[]): number => cards.filter((c) => col.has(c.id)).length

onMounted(() => { if (navigator.onLine) void game.refresh() })
</script>

<template>
  <div class="screen mine-screen">
    <header class="bar">
      <button type="button" class="ibtn pressable" aria-label="Πίσω" @click="router.push({ name: 'cards' })">
        <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" /></svg>
      </button>
      <h1 class="h">{{ GAME.door.my_cards }}</h1>
      <ManualButton />
    </header>
    <main class="mine-body">
      <p class="have"><b>{{ fill(GAME.cards.have, { n: col.owned.value.length, max: col.all.length }) }}</b><span v-if="col.owned.value.length < col.all.length">{{ GAME.cards.from_pack }}</span></p>
      <section v-for="s in TIERS" :key="s.t" class="band" :aria-labelledby="`tier-${s.t}`" :data-tier="s.t">
        <h2 :id="`tier-${s.t}`" class="th"><span>{{ GAME.cards.tiers[s.t] }}</span><TierMark :tier="s.t" /><span class="tc">{{ fill(GAME.cards.tier_count, { n: got(s.cards), max: s.cards.length }) }}</span></h2>
        <ul class="grid">
          <li v-for="c in s.cards" :key="c.id">
            <button v-if="col.has(c.id)" type="button" class="tb pressable" :aria-label="`${c.name_el}. ${c.effect_el}`" @click="openId = c.id">
              <CardTile :card="c" />
            </button>
            <CardTile v-else state="locked" :tier="s.t" />
          </li>
        </ul>
      </section>
    </main>
    <CardDetail :card="open" @close="openId = null" />
    <GameManual />
  </div>
</template>

<style scoped>
.mine-screen { background: var(--color-bg); }
.bar { display: flex; align-items: center; gap: 10px; padding: calc(10px + var(--safe-top)) 12px 6px; max-width: 1100px; width: 100%; margin: 0 auto; box-sizing: border-box; }
.h { flex: 1; margin: 0; font-family: var(--font-display); font-weight: 900; font-size: calc(30px * var(--text-scale)); line-height: 1; }
.ibtn { width: 44px; height: 44px; flex: none; border-radius: 12px; border: 3px solid currentColor; background: transparent; color: inherit; display: grid; place-items: center; padding: 0; }
.mine-body { flex: 1; overflow-y: auto; padding: 6px 12px calc(20px + var(--safe-bottom)); display: flex; flex-direction: column; gap: 12px; max-width: 1100px; width: 100%; margin: 0 auto; box-sizing: border-box; }
.have { margin: 0; display: flex; flex-direction: column; gap: 2px; font-size: calc(16px * var(--text-scale)); line-height: 1.4; }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
@media (min-width: 600px) { .grid { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
@media (min-width: 1024px) { .grid { grid-template-columns: repeat(6, minmax(0, 1fr)); } }
.band { display: flex; flex-direction: column; gap: 8px; }
.band + .band { margin-top: 10px; }
.th { margin: 0; display: flex; align-items: center; gap: 8px; font-family: var(--font-display); font-weight: 900; font-size: calc(22px * var(--text-scale)); line-height: 1.1; }
.tc { margin-left: auto; font-family: var(--font-body); font-weight: 600; font-size: calc(15px * var(--text-scale)); color: var(--color-text-muted); font-variant-numeric: tabular-nums; }
.tb { display: block; height: 100%; width: 100%; padding: 0; border: 0; background: none; border-radius: 16px; color: inherit; }
button:focus-visible { outline: 3px solid var(--color-text); outline-offset: 2px; }
</style>
