<script setup lang="ts">
// S15 Μάχη (/cards/play/:level, lazy chunk). Τράπουλα → «Κλείσε την πόρτα» → μάχη → νίκη / ήττα.
// Ένα canvas, requestAnimationFrame, μηχανή με σταθερό βήμα (accumulator). Η κατάσταση της μάχης ΔΕΝ είναι reactive
// (markRaw)· η Vue ζωγραφίζει μόνο HUD, κάρτες και διαλόγους, και το `hud` αλλάζει μόνο όταν αλλάζει κάτι που φαίνεται.
// Παύση: Οδηγίες («?»), visibilitychange, έξοδος από τη διαδρομή. Επανεκκίνηση από την παύση δεν μετράει ήττα.
// Τίποτα από τη μάχη δεν στέλνεται στον server (κανόνας 10). Η νίκη δεν δίνει κάρτες (κανόνας 6).
import { computed, markRaw, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import ManualButton from '@/components/game/ManualButton.vue'
import GameManual from '@/components/game/GameManual.vue'
import TierMark from '@/components/game/TierMark.vue'
import DeckPicker from '@/components/game/DeckPicker.vue'
import { useGameStore } from '@/stores/game'
import { useUiStore } from '@/stores/ui'
import { GAME, fill } from '@/lib/copy'
import { gameDev } from '@/lib/gameDev'
import { deckSize, level as levelDef, MAX_LEVELS } from '@/game/levels'
import { CARD_BY_ID } from '@/game/cards'
import { cx, DT, floorY, H, tapReady, W } from '@/game/engine'
import { Session } from '@/game/play'
import { Renderer } from '@/game/render/renderer'
import { loadBattleAssets, type BattleAssets } from '@/game/render/assets'
import * as sound from '@/game/sound'
import { cardArt, tapArt, uiArt } from '@/game/art'
import { manualOpen } from '@/game/manual'
import { useCollection } from '@/game/useCollection'
import type { CardDef, LevelDef } from '@/game/types'

const route = useRoute()
const router = useRouter()
const game = useGameStore()
const ui = useUiStore()
const col = useCollection()

const levelNo = computed(() => Number(route.params.level))
const L = computed<LevelDef | null>(() => {
  const n = levelNo.value
  return Number.isInteger(n) && n >= 1 && n <= MAX_LEVELS ? levelDef(n) : null
})
const locked = computed(() => !L.value || L.value.level > game.levelsOpen)
const stage = ref<'pick' | 'battle'>('pick')
const paused = ref(false)
const helped = ref(false)
const offerAnswered = ref(false)
const losses = computed(() => (L.value ? game.local.losses[String(L.value.level)] ?? 0 : 0))
const offerHelp = computed(() => losses.value >= 3 && !offerAnswered.value)

// ---- κατάσταση μάχης (όχι reactive) ----
const session = shallowRef<Session | null>(null)
let renderer: Renderer | null = null
let assets: BattleAssets | null = null
let assetsWorld = ''
const canvas = ref<HTMLCanvasElement | null>(null)
const sheetEl = ref<HTMLElement | null>(null)
const boardEl = ref<HTMLElement | null>(null)
let raf = 0
let last = 0
let acc = 0
let lastDeck: string[] = []
let recorded = false
let ro: ResizeObserver | null = null

const hud = reactive({
  ice: 0, lids: 0, maxLids: 3, clock: '', say: '', sel: '' as string, phase: 'ready' as Session['phase'], pop: 0,
  popX: 50, popY: 50, popBelow: false, tapOn: false, tapPct: 0, tapEnabled: true, sheet: false,
  state: 'play' as 'play' | 'win' | 'lose', why: '', live: '', calm: false,
  cards: [] as { id: string; cd: number; poor: boolean }[],
})

const deckCards = computed(() => (session.value ? session.value.B.deck : []))

function syncHud(): void {
  const s = session.value
  if (!s) return
  const B = s.B
  hud.ice = B.ice
  hud.lids = B.lids
  hud.maxLids = B.maxLids
  hud.clock = s.clockText()
  hud.say = s.say
  hud.sel = s.sel ?? ''
  hud.phase = s.phase
  hud.state = B.state
  hud.why = B.why
  hud.live = s.live
  hud.sheet = s.phase === 'over' && s.end > 1.3
  hud.tapEnabled = B.tapEnabled
  hud.tapOn = s.phase === 'run' && tapReady(B)
  hud.tapPct = B.tapEnabled && B.tapCd > 0 ? Math.round((1 - B.tapCd / 22) * 20) * 5 : 0
  for (let i = 0; i < hud.cards.length; i++) {
    const d = B.deck[i]
    const cd = Math.max(0, B.cds[d.id] ?? 0)
    const h = Math.round(cd / Math.max(0.1, d.cooldown_s) * 20) * 5
    if (hud.cards[i].cd !== h) hud.cards[i].cd = h
    const poor = B.ice < d.cost
    if (hud.cards[i].poor !== poor) hud.cards[i].poor = poor
  }
  const u = s.popUnit()
  hud.pop = u ? u.id : 0
  if (u) {
    hud.popX = Math.min(66, Math.max(34, cx(u.c) / W * 100))
    hud.popBelow = u.r === 0
    hud.popY = (u.r === 0 ? floorY(u.r) + 10 : floorY(u.r) - 78) / H * 100
  }
  if (s.phase === 'over' && !recorded && L.value) {
    recorded = true
    if (B.state === 'win') game.recordWin(L.value.level, B.lids)
    else game.recordLoss(L.value.level)
    offerAnswered.value = false
  }
}

// ---- βρόχος ----
const frozen = computed(() => paused.value || ui.helpOpen || manualOpen.value)
function loop(now: number): void {
  raf = requestAnimationFrame(loop)
  const s = session.value
  const d = Math.min(0.1, (now - last) / 1000)
  last = now
  if (!s || !renderer) return
  if (!frozen.value) {
    s.speed = gameDev.speed
    acc += d
    while (acc >= DT) { acc -= DT; s.tick(DT) }
  }
  renderer.draw(s, { showTap: !ui.helpOpen })
  syncHud()
}

function deckFor(ids: string[]): CardDef[] {
  return ids.map((id) => CARD_BY_ID.get(id)).filter((c): c is NonNullable<typeof c> => !!c)
}

async function begin(ids: string[]): Promise<void> {
  const l = L.value
  if (!l) return
  sound.unlock()
  lastDeck = ids
  game.setDeck(ids)
  stage.value = 'battle'
  paused.value = false
  recorded = false
  acc = 0
  const withHelp = helped.value
  const s = new Session({ level: l, deck: deckFor(ids), seed: (Date.now() ^ (l.level * 7919)) >>> 0, helped: withHelp, calm: ui.reduceMotion, sound: sound.play })
  session.value = markRaw(s)
  hud.cards = s.B.deck.map((d) => ({ id: d.id, cd: 0, poor: false }))
  helped.value = false
  await nextTick()
  if (!canvas.value) return
  if (!assets || assetsWorld !== l.world) {
    try {
      const a = await loadBattleAssets(l.world)
      if (session.value !== s) return                       // άλλη πίστα ή έξοδος όσο φόρτωνε
      assets = a
      assetsWorld = l.world
    } catch {
      // Εκτός σύνδεσης χωρίς cache: πίσω στην τράπουλα, όχι άδειο ταμπλό. Η βοήθεια που δέχτηκε το παιδί δεν χάνεται.
      if (session.value === s) { session.value = null; helped.value = withHelp; stage.value = 'pick' }
      return
    }
  }
  renderer = new Renderer(canvas.value, assets, s.B.lanes)
  fit()
  s.start()
  boardEl.value?.focus({ preventScroll: true })
}

function fit(): void {
  if (!renderer || !canvas.value) return
  renderer.resize(canvas.value.getBoundingClientRect().width || W, window.devicePixelRatio || 1)
}

function again(withHelp = false): void {
  helped.value = withHelp
  offerAnswered.value = true
  void begin(lastDeck)
}
/** Απάντηση στην προσφορά από το φύλλο ήττας: ναι ή όχι, ο μετρητής μηδενίζεται (απόφαση 17). */
function answerAndPlay(yes: boolean): void { answerOffer(yes); again(yes) }
function toDoor(): void { void router.push({ name: 'cards' }) }
function nextLevel(): void {
  if (!L.value) return
  void router.push({ name: 'cards-play', params: { level: L.value.level + 1 } })
}
const hasNext = computed(() => !!L.value && L.value.level < MAX_LEVELS && L.value.level + 1 <= game.levelsOpen)
function answerOffer(yes: boolean): void {
  offerAnswered.value = true
  helped.value = yes
  if (L.value) game.resetLosses(L.value.level)
}

// ---- είσοδος ----
function boardPoint(e: PointerEvent): { x: number; y: number } | null {
  const el = canvas.value
  if (!el) return null
  const r = el.getBoundingClientRect()
  if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) return null
  return { x: (e.clientX - r.left) / r.width * W, y: (e.clientY - r.top) / r.height * H }
}
let drag: { id: string } | null = null
function onBoardDown(e: PointerEvent): void {
  sound.unlock()
  const p = boardPoint(e)
  if (p) session.value?.pointer(p.x, p.y)
}
function onBoardMove(e: PointerEvent): void {
  const s = session.value
  if (!s) return
  const p = boardPoint(e)
  s.hover = p
}
function onBoardLeave(): void { if (!drag && session.value) session.value.hover = null }
function onWindowUp(e: PointerEvent): void {
  const d = drag
  drag = null
  const s = session.value
  if (!d || !s) return
  const p = boardPoint(e)
  if (p && s.sel === d.id) s.pointer(p.x, p.y)
}
function onWindowMove(e: PointerEvent): void {
  if (!drag || !session.value) return
  session.value.hover = boardPoint(e)
}
function onCardDown(id: string, e: PointerEvent): void {
  sound.unlock()
  const s = session.value
  if (!s) return
  if (e.pointerType !== 'mouse' || e.button === 0) {
    const was = s.sel === id
    if (!was) s.selectCard(id)
    drag = s.sel === id ? { id } : null
  }
}
function onCardClick(id: string, e: MouseEvent): void {
  // Πληκτρολόγιο (detail 0): επιλογή. Το δάχτυλο / ποντίκι επιλέγει ήδη στο pointerdown.
  if (e.detail === 0) session.value?.selectCard(id)
}
function onBoardKey(e: KeyboardEvent): void {
  const s = session.value
  if (!s || s.phase !== 'run' || frozen.value) return
  const k = e.key
  // Κουμπί μέσα στο ταμπλό («Βγάλ' το»): το Enter είναι δικό του.
  if (e.target !== e.currentTarget && k !== 'Escape') return
  if (k === 'ArrowLeft') s.moveCursor(-1, 0)
  else if (k === 'ArrowRight') s.moveCursor(1, 0)
  else if (k === 'ArrowUp') s.moveCursor(0, -1)
  else if (k === 'ArrowDown') s.moveCursor(0, 1)
  else if (k === 'Enter' || k === ' ') s.enterCursor()
  else if (k === 'Escape') s.cancel()
  else return
  e.preventDefault()
}
function onWindowKey(e: KeyboardEvent): void {
  const s = session.value
  if (!s || s.phase !== 'run' || frozen.value || e.altKey || e.ctrlKey || e.metaKey) return
  const n = Number(e.key)
  if (Number.isInteger(n) && n >= 1 && n <= s.B.deck.length) { s.selectCard(s.B.deck[n - 1].id); e.preventDefault() }
}
function tapButton(): void { session.value?.toggleTap() }
/** Το μενού του φαγητού κλείνει: η εστίαση γυρίζει στο ταμπλό, αλλιώς το πληκτρολόγιο χάνει τη θέση του. */
function focusBoard(): void { boardEl.value?.focus({ preventScroll: true }) }
function removePop(): void { session.value?.removePop(); focusBoard() }

// ---- ήχος ----
const muted = computed(() => game.local.mute)
function toggleMute(): void {
  game.setMute(!muted.value)
  sound.setMuted(game.local.mute)
  if (!game.local.mute) sound.unlock()
}

// ---- παύση ----
function pause(): void { if (session.value && session.value.phase !== 'over') paused.value = true }
function resume(): void { paused.value = false; last = performance.now(); sound.unlock() }
function onVisibility(): void {
  if (document.visibilityState === 'hidden') { pause(); sound.suspend() }
}
/** Φύλλο παύσης ή τέλους ανοιχτό: παίρνει την εστίαση, ό,τι είναι από κάτω γίνεται inert. */
const sheetOpen = computed(() => stage.value === 'battle' && (paused.value || hud.sheet))
watch(sheetOpen, async (open) => {
  await nextTick()
  if (open) sheetEl.value?.focus({ preventScroll: true })
  else focusBoard()
})
function onSheetKey(e: KeyboardEvent): void {
  if (e.key === 'Escape' && !hud.sheet) { e.preventDefault(); resume(); return }
  if (e.key !== 'Tab' || !sheetEl.value) return
  const items = Array.from(sheetEl.value.querySelectorAll<HTMLElement>('button:not([disabled])'))
  if (!items.length) return
  const first = items[0], end = items[items.length - 1], active = document.activeElement
  if (e.shiftKey && (active === first || active === sheetEl.value)) { e.preventDefault(); end.focus() }
  else if (!e.shiftKey && active === end) { e.preventDefault(); first.focus() }
}
onBeforeRouteLeave(() => { paused.value = true; return true })
watch(frozen, (f) => { if (!f) last = performance.now() })
watch(() => ui.reduceMotion, (c) => session.value?.setCalm(c))
watch(() => gameDev.seq, () => {
  const s = session.value
  if (s && (gameDev.command === 'win' || gameDev.command === 'lose')) s.forceEnd(gameDev.command === 'win')
})
// Νέα πίστα στην ίδια οθόνη («Επόμενη πίστα» ή DevPanel): ξανά από την τράπουλα.
watch(levelNo, () => { session.value = null; renderer = null; stage.value = 'pick'; paused.value = false; offerAnswered.value = false })

onMounted(() => {
  sound.setMuted(game.local.mute)
  last = performance.now()
  raf = requestAnimationFrame(loop)
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('pointerup', onWindowUp)
  window.addEventListener('pointermove', onWindowMove)
  window.addEventListener('keydown', onWindowKey)
  window.addEventListener('resize', fit)
  if ('ResizeObserver' in window) {
    ro = new ResizeObserver(() => fit())
    watch(canvas, (el, old) => { if (old) ro?.unobserve(old); if (el) ro?.observe(el) }, { immediate: true })
  }
  if (navigator.onLine) void game.refresh()
})
onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  document.removeEventListener('visibilitychange', onVisibility)
  window.removeEventListener('pointerup', onWindowUp)
  window.removeEventListener('pointermove', onWindowMove)
  window.removeEventListener('keydown', onWindowKey)
  window.removeEventListener('resize', fit)
  ro?.disconnect()
  sound.suspend()
})

// ---- κείμενα ----
const goal = computed(() => (L.value ? fill(GAME.battle.goal, { time: L.value.clock[1] }) : ''))
const winTitle = computed(() => (L.value?.world === 'night' ? GAME.end.win_night : L.value?.world === 'freezer' ? GAME.end.win_freezer : GAME.end.win_day))
const winText = computed(() => (hud.lids >= 3 ? GAME.end.win_text_3 : GAME.end.win_text))
const loseText = computed(() => (hud.why === 'boss' ? GAME.end.lose_boss : GAME.end.lose_text))
const lidsLabel = computed(() => fill(GAME.battle.lids, { n: hud.lids }))
const tapText = computed(() => (!hud.tapEnabled ? GAME.battle.tap_off : hud.sel === 'tap' ? GAME.battle.tap_pick : hud.tapOn ? GAME.battle.tap_ready : GAME.battle.tap_wait))
const info = computed(() => {
  const c = hud.sel && hud.sel !== 'tap' ? CARD_BY_ID.get(hud.sel) : null
  return c ? `${c.name_el}: ${c.effect_el.charAt(0).toLowerCase()}${c.effect_el.slice(1)}.` : ''
})
const cardLabel = (id: string): string => {
  const c = CARD_BY_ID.get(id)
  return c ? fill(GAME.battle.card_label, { name: c.name_el, cost: c.cost, effect: c.effect_el }) : id
}
const sizeOfDeck = computed(() => (L.value ? deckSize(L.value) : 5))
const lidSlots = computed(() => Array.from({ length: hud.maxLids }, (_, i) => i < hud.lids))
</script>

<template>
  <div class="battle" :class="{ 'battle--pick': stage === 'pick' }">
    <!-- Τράπουλα ή κλειδωμένη πίστα -->
    <template v-if="stage === 'pick'">
      <header class="bar">
        <button type="button" class="ibtn pressable" aria-label="Πίσω" @click="router.push({ name: 'cards-levels' })">
          <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" /></svg>
        </button>
        <h1 class="lvl">{{ L?.name_el }}</h1>
        <ManualButton />
      </header>
      <main class="pickbody">
        <p v-if="locked" class="locked"><img :src="uiArt('lock')" alt="" width="40" height="40" />{{ GAME.levels.locked }}</p>
        <template v-else>
          <p class="goal">{{ goal }}</p>
          <div v-if="offerHelp" class="offer" role="group" :aria-label="GAME.tap_lines.help_offer">
            <p>{{ GAME.tap_lines.help_offer }}</p>
            <div class="row2">
              <button type="button" class="b b--go pressable" @click="answerOffer(true)">{{ GAME.tap_lines.help_yes }}</button>
              <button type="button" class="b pressable" @click="answerOffer(false)">{{ GAME.tap_lines.help_no }}</button>
            </div>
          </div>
          <DeckPicker :owned="col.owned.value" :size="sizeOfDeck" :initial="game.local.deck" @start="begin" />
        </template>
      </main>
    </template>

    <!-- Μάχη -->
    <template v-else>
      <div class="g" :inert="sheetOpen">
        <div class="hud">
          <div class="hgroup">
            <button type="button" class="ibtn ibtn--dark pressable" :aria-label="GAME.battle.pause" @click="pause"><img :src="uiArt('pause')" alt="" width="18" height="18" /></button>
            <button type="button" class="ibtn ibtn--dark pressable" :aria-label="muted ? GAME.battle.unmute : GAME.battle.mute" :aria-pressed="muted" @click="toggleMute">
              <img :src="uiArt(muted ? 'sound-off' : 'sound-on')" alt="" width="24" height="24" />
            </button>
          </div>
          <div class="clock" aria-hidden="true">{{ hud.clock }}</div>
          <div class="hgroup">
            <div class="lids" role="img" :aria-label="lidsLabel">
              <img v-for="(on, i) in lidSlots" :key="i" :src="uiArt(on ? 'lid' : 'lid-empty')" alt="" width="24" height="20" />
            </div>
            <ManualButton dark />
          </div>
        </div>

        <div class="bd">
          <div ref="boardEl" class="board" tabindex="0" :aria-label="GAME.battle.board" role="application" @keydown="onBoardKey">
            <canvas ref="canvas" class="cv" aria-hidden="true" @pointerdown="onBoardDown" @pointermove="onBoardMove" @pointerleave="onBoardLeave" />
            <div v-if="hud.say" class="say" aria-hidden="true">{{ hud.say }}</div>
            <div v-if="hud.pop" class="pop" :class="{ 'pop--below': hud.popBelow }" :style="{ left: hud.popX + '%', top: hud.popY + '%' }">
              <button type="button" class="pb pressable" @click="removePop">{{ GAME.battle.remove }}</button>
            </div>
          </div>
        </div>

        <div class="pn">
          <div class="row">
            <div class="ice" role="img" :aria-label="`${GAME.battle.ice}: ${hud.ice}`">
              <img :src="uiArt('ice')" alt="" width="28" height="28" /><span aria-hidden="true">{{ hud.ice }}</span>
            </div>
            <button type="button" class="tapbtn pressable" :class="{ 'tapbtn--on': hud.sel === 'tap' }" :disabled="!hud.tapOn && hud.sel !== 'tap'" @click="tapButton">
              <span class="fill" aria-hidden="true" :style="{ width: hud.tapPct + '%' }" /><span class="tt">{{ tapText }}</span>
            </button>
          </div>
          <div class="cards" :class="{ 'cards--4': hud.cards.length === 4 }">
            <button v-for="(c, i) in hud.cards" :key="c.id" type="button" class="card" :class="[`card--t${deckCards[i]?.set ?? 0}`, { 'card--on': hud.sel === c.id }]"
              :aria-pressed="hud.sel === c.id" :aria-label="cardLabel(c.id)" :aria-keyshortcuts="String(i + 1)"
              @pointerdown="onCardDown(c.id, $event)" @click="onCardClick(c.id, $event)">
              <span class="art"><img :src="cardArt(c.id)" alt="" width="120" height="120" draggable="false" /><TierMark class="tm" :tier="deckCards[i]?.set ?? 0" /></span>
              <span class="nm">{{ deckCards[i]?.name_el }}</span>
              <span class="cs">{{ deckCards[i]?.cost }}</span>
              <span class="cdv" aria-hidden="true" :style="{ height: c.cd + '%' }" />
              <span v-if="c.poor && hud.sel !== c.id" class="poor" aria-hidden="true" />
            </button>
          </div>
          <p class="info">{{ info }}</p>
        </div>
      </div>
      <p class="visually-hidden" aria-live="polite">{{ hud.live }}</p>

      <!-- Παύση / τέλος -->
      <div v-if="sheetOpen" class="scrim" data-battle-sheet>
        <div ref="sheetEl" class="sheet" role="dialog" aria-modal="true" aria-labelledby="sheet-t" tabindex="-1" @keydown="onSheetKey">
          <template v-if="hud.sheet && hud.state === 'win'">
            <img v-if="!ui.helpOpen" class="pic" :src="tapArt('happy')" alt="" width="112" height="112" />
            <h2 id="sheet-t">{{ winTitle }}</h2>
            <p>{{ winText }}</p>
            <button v-if="hasNext" type="button" class="b b--go pressable" @click="nextLevel">{{ GAME.end.next }}</button>
            <button type="button" class="b pressable" :class="{ 'b--go': !hasNext }" @click="again()">{{ GAME.end.again }}</button>
            <button type="button" class="b pressable" @click="toDoor">{{ GAME.end.back }}</button>
          </template>
          <template v-else-if="hud.sheet">
            <img v-if="!ui.helpOpen" class="pic" :src="tapArt('dizzy')" alt="" width="112" height="112" />
            <h2 id="sheet-t">{{ GAME.end.lose }}</h2>
            <p>{{ loseText }}</p>
            <p class="hint" data-lose-hint>{{ game.complete ? GAME.end.lose_hint_full : GAME.end.lose_hint }}</p>
            <template v-if="offerHelp">
              <p class="offer-t">{{ GAME.tap_lines.help_offer }}</p>
              <button type="button" class="b b--go pressable" @click="answerAndPlay(true)">{{ GAME.tap_lines.help_yes }}</button>
              <button type="button" class="b pressable" @click="answerAndPlay(false)">{{ GAME.tap_lines.help_no }}</button>
            </template>
            <button v-else type="button" class="b b--go pressable" @click="again()">{{ GAME.end.again }}</button>
            <button type="button" class="b pressable" @click="toDoor">{{ GAME.end.back }}</button>
          </template>
          <template v-else>
            <h2 id="sheet-t">{{ GAME.battle.pause }}</h2>
            <p>{{ GAME.battle.pause_text }}</p>
            <button type="button" class="b b--go pressable" @click="resume">{{ GAME.battle.resume }}</button>
            <button type="button" class="b pressable" @click="manualOpen = true">{{ GAME.manual.title }}</button>
            <button type="button" class="b pressable" @click="again()">{{ GAME.end.again }}</button>
            <button type="button" class="b pressable" @click="toDoor">{{ GAME.end.back }}</button>
          </template>
        </div>
      </div>
    </template>
    <GameManual />
  </div>
</template>

<style scoped>
.battle { --game-focus: #7fc8ff; --ink: #0b1230; --deep: #050918; --panel: #24346e; --line: #33468c; --fg: #f4f7ff; --muted: #c9d2f0;
  height: 100dvh; box-sizing: border-box; background: var(--ink); color: var(--fg); display: flex; flex-direction: column; overflow: hidden;
  user-select: none; -webkit-user-select: none; font-family: var(--font-body); }
.battle--pick { --game-focus: var(--color-text); background: var(--color-bg); color: var(--color-text); }
button { font: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
button:disabled { cursor: default; }
button:focus-visible, .board:focus-visible { outline: 3px solid var(--game-focus); outline-offset: 2px; }

/* ---- τράπουλα ---- */
.bar { display: flex; align-items: center; gap: 10px; padding: calc(10px + var(--safe-top)) 12px 6px; max-width: 1100px; width: 100%; margin: 0 auto; box-sizing: border-box; }
.lvl { flex: 1; min-width: 0; margin: 0; font-family: var(--font-display); font-weight: 900; font-size: calc(30px * var(--text-scale)); line-height: 1; }
.ibtn { width: 44px; height: 44px; flex: none; border-radius: 12px; border: 3px solid currentColor; background: transparent; color: inherit; display: grid; place-items: center; padding: 0; }
.ibtn--dark { background: var(--panel); border: 0; }
.pickbody { flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 10px; padding: 4px 12px calc(14px + var(--safe-bottom)); max-width: 1100px; width: 100%; margin: 0 auto; box-sizing: border-box; }
.goal { margin: 0; font-weight: 700; font-size: calc(17px * var(--text-scale)); }
.locked { display: flex; flex-direction: column; align-items: center; gap: 12px; margin: auto; font-weight: 700; font-size: calc(18px * var(--text-scale)); text-align: center; }
.offer { border: 3px solid var(--color-text); border-radius: 14px; padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; }
.offer p { margin: 0; font-weight: 600; }
.row2 { display: flex; gap: 8px; }
.row2 .b { flex: 1; }

/* ---- μάχη ---- */
.g { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr); grid-template-rows: auto minmax(0, 1fr) auto; grid-template-areas: "hud" "bd" "pn"; gap: 8px;
  padding: calc(8px + var(--safe-top)) 10px calc(10px + var(--safe-bottom)); width: 100%; max-width: 560px; margin: 0 auto; box-sizing: border-box; }
.hud { grid-area: hud; display: flex; align-items: center; justify-content: space-between; gap: 6px; min-width: 0; }
.hgroup { display: flex; align-items: center; gap: 6px; }
.clock { background: var(--deep); border: 3px solid var(--line); border-radius: 10px; padding: 2px 12px; font-family: var(--font-display); font-weight: 800;
  font-size: calc(26px * var(--text-scale)); letter-spacing: 1px; line-height: 1.15; color: #8cf0c8; font-variant-numeric: tabular-nums; }
/* Τα καπάκια έχουν σκούρο περίγραμμα: θέλουν ανοιχτό φόντο για να μη φαίνονται κομμένα */
.lids { display: flex; gap: 2px; background: #c3d3ee; border-radius: 9px; padding: 5px 5px 4px; }
.lids img { display: block; width: 21px; height: auto; }
@media (max-width: 374px) { .clock { padding: 2px 8px; font-size: calc(23px * var(--text-scale)); } .lids { padding: 5px 3px 4px; gap: 0; } .lids img { width: 18px; } }
.bd { grid-area: bd; container-type: size; min-height: 0; display: grid; place-items: center; }
.board { position: relative; width: min(100cqw, 100cqh * 390 / 456); aspect-ratio: 390 / 456; border-radius: 18px; }
.cv { display: block; width: 100%; height: 100%; border-radius: 18px; touch-action: none; cursor: pointer; }
.say { position: absolute; left: 50%; top: 10px; transform: translateX(-50%); width: max-content; max-width: 86%; box-sizing: border-box; background: #fff; color: var(--ink);
  border-radius: 14px; padding: 8px 14px; font-weight: 600; font-size: calc(15px * var(--text-scale)); line-height: 1.3; text-align: center; pointer-events: none; }
.pop { --game-focus: var(--ink); position: absolute; transform: translate(-50%, -100%); background: #fff; border-radius: 14px; padding: 6px; display: flex; gap: 6px; box-shadow: 0 6px 0 rgba(5, 9, 24, 0.45); }
.pop--below { transform: translate(-50%, 0); }
.pb { border: 0; border-radius: 10px; min-height: 44px; padding: 0 12px; background: #dde6f2; color: var(--ink); font-weight: 700; font-size: calc(15px * var(--text-scale)); white-space: nowrap; display: inline-flex; align-items: center; gap: 6px; }
.pn { grid-area: pn; display: flex; flex-direction: column; gap: 8px; }
.row { display: flex; gap: 8px; align-items: stretch; }
.ice { display: flex; align-items: center; gap: 8px; background: var(--panel); border-radius: 12px; padding: 0 14px 0 10px; min-height: 48px; min-width: 92px; box-sizing: border-box;
  font-family: var(--font-display); font-weight: 800; font-size: calc(28px * var(--text-scale)); font-variant-numeric: tabular-nums; }
.tapbtn { flex: 1; position: relative; overflow: hidden; border: 3px solid var(--panel); border-radius: 12px; background: var(--panel); color: var(--fg); min-height: 48px;
  font-weight: 700; font-size: calc(15px * var(--text-scale)); padding: 0 10px; }
.tapbtn--on { border-color: var(--color-primary); }
.tapbtn:disabled { color: var(--muted); }
.tapbtn .fill { position: absolute; left: 0; top: 0; bottom: 0; background: #3b52a6; }
.tapbtn .tt { position: relative; }
.cards { display: flex; gap: 6px; }
.card { flex: 1 1 0; min-width: 0; position: relative; overflow: hidden; border: 3px solid var(--ink); border-radius: 12px; background: #e9f0f9; color: var(--ink);
  padding: 4px 0 6px; display: flex; flex-direction: column; align-items: center; touch-action: none; }
.card--t1 { background: #cdeedb; }
.card--t2 { background: #cfe2ff; }
.card--t3 { background: #dcd0fb; }
.card--on { border-color: var(--color-primary); transform: translateY(-5px); }
.card .art { position: relative; display: block; width: min(52px, 100%); aspect-ratio: 1; margin-bottom: 4px; pointer-events: none; }
.card .art img { display: block; width: 100%; height: 100%; border-radius: 10px; }
.card .tm { position: absolute; left: 50%; bottom: -5px; transform: translateX(-50%) scale(0.86); }
.nm { font-family: var(--font-display); font-weight: 800; font-size: min(calc(15px * var(--text-scale)), 4.7vw); line-height: 1.1; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 0 2px; }
.cs { font-weight: 700; font-size: calc(14px * var(--text-scale)); line-height: 1.1; }
.cdv { position: absolute; left: 0; right: 0; top: 0; background: rgba(11, 18, 48, 0.62); pointer-events: none; }
.poor { position: absolute; inset: 0; background: rgba(11, 18, 48, 0.42); pointer-events: none; }
.info { margin: 0; min-height: 20px; font-size: calc(14px * var(--text-scale)); line-height: 1.35; color: var(--muted); text-align: center; }

.scrim { position: fixed; inset: 0; z-index: 30; background: rgba(5, 9, 24, 0.72); display: flex; align-items: center; justify-content: center; padding: 20px; }
.sheet { --game-focus: var(--ink); outline: none; position: relative; background: #fff; color: var(--ink); border: 4px solid var(--ink); border-radius: 20px; padding: 22px; width: 100%; max-width: 340px; box-sizing: border-box;
  display: flex; flex-direction: column; align-items: center; gap: 10px; text-align: center; }
.sheet h2 { margin: 0; font-family: var(--font-display); font-weight: 900; font-size: calc(32px * var(--text-scale)); line-height: 1.05; }
.sheet p { margin: 0; font-size: calc(16px * var(--text-scale)); line-height: 1.45; }
.sheet .offer-t { font-weight: 700; }
.sheet .hint { border-radius: 12px; background: #e9f0f9; padding: 10px 12px; font-size: calc(15px * var(--text-scale)); }
.sheet { max-height: 100%; overflow-y: auto; }
.pic { width: 112px; height: 112px; }
.b { width: 100%; border: 0; border-radius: 12px; min-height: 50px; background: #dde6f2; color: var(--ink); font-weight: 700; font-size: calc(18px * var(--text-scale)); }
.b--go { background: var(--color-primary); color: var(--color-on-primary); }

/* Κίνηση: η μάχη εμφανίζεται με fade, το φύλλο παύσης / τέλους ανεβαίνει λίγο, η επιλεγμένη κάρτα σηκώνεται ομαλά. Μόνο είσοδος:
   το φύλλο φεύγει αμέσως, γιατί το ρολόι ξαναρχίζει. */
.g { animation: fade-in var(--motion-sheet) ease; }
.scrim { animation: fade-in var(--motion) ease; }
.scrim .sheet { animation: sheet-up var(--motion-sheet) var(--ease-out); }
.card { transition: transform var(--motion) var(--ease-out), border-color var(--motion) ease; }
.pop { animation: fade-in calc(var(--motion) * 0.7) ease; }
@keyframes fade-in { from { opacity: 0; } }
@keyframes sheet-up { from { opacity: 0; transform: translateY(18px) scale(0.97); } }

/* Όρθιο tablet: η διάταξη του κινητού, με μεγαλύτερες κάρτες. Το ταμπλό δίπλα στους ελέγχους θα έμενε μικροσκοπικό. */
@media (min-width: 600px) and (orientation: portrait) {
  .card .art { width: min(84px, 100%); }
}
/* Από 760 px σε πλάγια οθόνη: ταμπλό αριστερά, έλεγχοι δεξιά (όπως το demo). */
@media (min-width: 760px) and (orientation: landscape) {
  .g { grid-template-columns: minmax(0, 1fr) 400px; grid-template-rows: auto minmax(0, 1fr); grid-template-areas: "bd hud" "bd pn"; gap: 12px 24px; max-width: 1200px; padding: 18px 20px; }
  .pn { justify-content: flex-start; }
  /* Ίδιο πλάτος για όλες τις κάρτες: τρεις στη σειρά, ή τέσσερις όταν η τράπουλα έχει τέσσερις. Καμία δεν απλώνεται. */
  .cards { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
  .cards--4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .card { padding: 6px 4px 8px; }
  .card .art { width: min(84px, 100%); }
  .nm { white-space: normal; text-align: center; overflow-wrap: anywhere; }
  .cs { margin-top: auto; }
}
</style>
