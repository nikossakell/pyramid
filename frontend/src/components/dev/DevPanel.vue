<script setup lang="ts">
// DevPanel (2026-12-22): εργαλείο ανάπτυξης στη θέση του παλιού συρταριού δεξιά του M01. Κουμπιά που αλλάζουν ΜΟΝΟ την
// κατάσταση του frontend: animation του Ταπ, «το γεύμα καταγράφηκε» (S11 με ενδεικτικές ομάδες, χωρίς αποθήκευση),
// toasts, εκτός σύνδεσης, νέο μήνυμα Βοηθού, M01 / M09, θέμα. Καμία κλήση στο API, κανένα audit, τίποτα στη βάση.
// Φαίνεται μόνο στο `npm run dev` ή όταν ο server έχει DIAGNOSTICS=true (όπως τα Διαγνωστικά)· ποτέ στην κονσόλα.
import { computed, nextTick, ref } from 'vue'
import { useRouter } from 'vue-router'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import TapMascot from '@/components/mascot/TapMascot.vue'
import type { EmoteKind, TapState } from '@/components/mascot/tapStates'
import type { Rng } from '@/components/mascot/tapRandom'
import type { Theme } from '@/stores/ui'
import { useUiStore } from '@/stores/ui'
import { useAuthStore } from '@/stores/auth'
import { useChatStore } from '@/stores/chat'
import { useMealsStore } from '@/stores/meals'
import { useDiagnosticsStore } from '@/stores/diagnostics'
import { DEV_PREFIX, useGameStore } from '@/stores/game'
import { devCommand, gameDev } from '@/lib/gameDev'

const ui = useUiStore()
const auth = useAuthStore()
const chat = useChatStore()
const meals = useMealsStore()
const diag = useDiagnosticsStore()
const game = useGameStore()
const router = useRouter()

const enabled = computed(() => import.meta.env.DEV || diag.enabled)
const open = ref(false)

// ---- Ταπ: προεπισκόπηση μέσα στο συρτάρι. Το :key ξαναπαίζει την ίδια κατάσταση.
const FALLBACK_GROUPS = ['vegetables', 'fruit', 'whole_grains']
const groups = computed(() => {
  const codes = meals.shownGroups.map((g) => g.code)
  return codes.length ? codes.slice(0, 3) : FALLBACK_GROUPS
})
const NOT_CLUMSY: Rng = () => 0.99       // shouldBeClumsy: rng() < 1/6
const CLUMSY: Rng = () => 0
const tapState = ref<TapState>('idle')
const tapRng = ref<Rng>(NOT_CLUMSY)
const tapKey = ref(0)
const tapRef = ref<InstanceType<typeof TapMascot> | null>(null)

function playTap(state: TapState, clumsy = false): void {
  tapRng.value = clumsy ? CLUMSY : NOT_CLUMSY
  tapState.value = state
  tapKey.value++
}
async function emote(kind: EmoteKind): Promise<void> {
  if (tapState.value !== 'idle') { playTap('idle'); await nextTick() }
  tapRef.value?.emote(kind)
}

const TAP_BUTTONS: { label: string; run: () => void }[] = [
  { label: 'Πέφτει το φαγητό (save)', run: () => playTap('save') },
  { label: 'Αδέξιος (clumsy)', run: () => playTap('save', true) },
  { label: 'Νέα κάρτα', run: () => playTap('newCard') },
  { label: 'Αντίο', run: () => playTap('bye') },
  { label: 'Νυστάζει (empty)', run: () => playTap('empty') },
  { label: 'Ψάχνει (waiting)', run: () => playTap('waiting') },
  { label: 'Εκτός σύνδεσης', run: () => playTap('offline') },
  { label: 'Ηρεμία (idle)', run: () => playTap('idle') },
]
const EMOTES: { label: string; kind: EmoteKind }[] = [
  { label: 'Κρυφοκοιτάζει', kind: 'peek' },
  { label: 'Ζαλίζεται', kind: 'dizzy' },
  { label: 'Σσσ', kind: 'shh' },
]

// ---- Ροές και ειδοποιήσεις (μόνο frontend)
function mealLogged(): void {
  open.value = false
  router.push({ name: 'saved', query: { slot: 'lunch', groups: groups.value.join(',') } })
}
function chatMessage(): void {
  chat.unread++
}
function toggleOffline(): void {
  ui.online = !ui.online
  if (ui.online) {
    ui.reconnected = true
    setTimeout(() => { ui.reconnected = false }, 3000)
  }
}
function openHelp(): void {
  open.value = false
  ui.helpOpen = true
}
function previewM09(): void {
  open.value = false
  auth.sessionExpired = true
}
// ---- Fridge Fight (μόνο στη συσκευή: τίποτα στον server, τα ψεύτικα πακέτα dev-… δεν στέλνονται)
const levelN = ref(1)
function pack(cards: string[]): void {
  const day = new Date().toISOString().slice(0, 10)
  meals.cards = [...meals.cards, { id: `${DEV_PREFIX}${Date.now()}`, day, opened: false, cards }]
  open.value = false
  router.push({ name: 'cards' })
}
function startLevel(): void {
  const n = Math.max(1, Math.min(84, Math.floor(levelN.value) || 1))
  game.dev.allLevels = true
  open.value = false
  router.push({ name: 'cards-play', params: { level: n } })
}
function clearGame(): void { game.clearLocal(); gameDev.speed = 1 }

const THEMES: { label: string; value: Theme }[] = [
  { label: 'Φωτεινό', value: 'light' },
  { label: 'Σκούρο', value: 'dark' },
  { label: 'Αυτόματο', value: 'auto' },
]
</script>

<template>
  <template v-if="enabled">
    <button type="button" class="devfab" data-test="dev-open" aria-label="Dev panel" @click="open = true">Dev</button>
    <BottomSheet :open="open" title="Dev panel" placement="drawer" close-button @close="open = false">
      <div class="dev" data-test="dev-panel">
        <p class="note">Αλλάζει μόνο ό,τι βλέπεις σε αυτή τη συσκευή. Τίποτα δεν στέλνεται ή αποθηκεύεται.</p>

        <section class="sec">
          <h3>Ταπ</h3>
          <div class="stage">
            <TapMascot ref="tapRef" :key="tapKey" :state="tapState" :groups="groups" :rng="tapRng" :size="140" />
          </div>
          <div class="grid">
            <button v-for="b in TAP_BUTTONS" :key="b.label" type="button" class="btn" @click="b.run">{{ b.label }}</button>
          </div>
          <div class="grid grid--3">
            <button v-for="e in EMOTES" :key="e.kind" type="button" class="btn btn--soft" @click="emote(e.kind)">{{ e.label }}</button>
          </div>
        </section>

        <section class="sec">
          <h3>Ροές</h3>
          <div class="grid">
            <button type="button" class="btn" data-test="dev-meal-logged" :disabled="!auth.isLoggedIn" @click="mealLogged">Το γεύμα καταγράφηκε</button>
            <button type="button" class="btn" data-test="dev-chat-unread" @click="chatMessage">Νέο μήνυμα Βοηθού</button>
            <button type="button" class="btn" @click="openHelp">Γραμμές υποστήριξης (M01)</button>
            <button type="button" class="btn" @click="previewM09">Η σύνδεση έληξε (M09)</button>
          </div>
        </section>

        <section class="sec">
          <h3>Μηνύματα και σύνδεση</h3>
          <div class="grid">
            <button type="button" class="btn" @click="ui.toast('Το γεύμα καταγράφηκε.', 'success')">Toast επιτυχίας</button>
            <button type="button" class="btn" @click="ui.toast('Ενημέρωση για δοκιμή.', 'info')">Toast πληροφορίας</button>
            <button type="button" class="btn" @click="ui.toast('Κάτι πήγε στραβά. Δοκίμασε ξανά.', 'error')">Toast σφάλματος</button>
            <button type="button" class="btn" :class="{ 'btn--on': !ui.online }" data-test="dev-offline" @click="toggleOffline">
              {{ ui.online ? 'Εκτός σύνδεσης' : 'Ξανά σε σύνδεση' }}
            </button>
          </div>
        </section>

        <section class="sec">
          <h3>Fridge Fight</h3>
          <div class="grid">
            <button type="button" class="btn" data-test="dev-pack" @click="pack(['tomato'])">Πακέτο με κάρτα</button>
            <button type="button" class="btn" data-test="dev-pack-empty" @click="pack([])">Άδειο πακέτο</button>
            <button type="button" class="btn" :class="{ 'btn--on': game.dev.allCards }" @click="game.dev.allCards = !game.dev.allCards">Όλες οι κάρτες</button>
            <button type="button" class="btn" :class="{ 'btn--on': game.dev.allLevels }" @click="game.dev.allLevels = !game.dev.allLevels">Όλες οι πίστες</button>
            <button type="button" class="btn" @click="devCommand('win')">Νίκη τώρα</button>
            <button type="button" class="btn" @click="devCommand('lose')">Ήττα τώρα</button>
            <button type="button" class="btn" :class="{ 'btn--on': gameDev.speed === 1 }" @click="gameDev.speed = 1">Ταχύτητα ×1</button>
            <button type="button" class="btn" :class="{ 'btn--on': gameDev.speed === 4 }" @click="gameDev.speed = 4">Ταχύτητα ×4</button>
          </div>
          <div class="grid">
            <label class="lvlin">Πίστα <input v-model.number="levelN" type="number" min="1" max="84" inputmode="numeric" /></label>
            <button type="button" class="btn" @click="startLevel">Ξεκίνα πίστα {{ levelN }}</button>
          </div>
          <button type="button" class="btn btn--soft" @click="clearGame">Καθάρισε παιχνίδι</button>
        </section>

        <section class="sec">
          <h3>Θέμα</h3>
          <div class="grid grid--3">
            <button v-for="t in THEMES" :key="t.value" type="button" class="btn" :class="{ 'btn--on': ui.prefs.theme === t.value }"
                    :aria-pressed="ui.prefs.theme === t.value" @click="ui.setPrefs({ theme: t.value })">{{ t.label }}</button>
          </div>
        </section>
      </div>
    </BottomSheet>
  </template>
</template>

<style scoped>
.devfab { position: fixed; right: 12px; bottom: calc(96px + var(--safe-bottom, 0px)); z-index: 65; height: 32px; padding: 0 12px; border: 0;
  border-radius: 999px; background: #000; color: #fff; font-size: 12px; font-weight: 700; opacity: .75; }
.devfab:hover { opacity: 1; }
@media (min-width: 1024px) { .devfab { bottom: 12px; } }
.dev { display: flex; flex-direction: column; gap: 20px; }
.note { margin: -4px 0 0; font-size: 13px; color: var(--color-text-muted); }
.sec { display: flex; flex-direction: column; gap: 10px; }
h3 { margin: 0; font-size: 13px; font-weight: 800; letter-spacing: .04em; text-transform: uppercase; color: var(--color-text-muted); }
.stage { display: flex; justify-content: center; padding: 28px 0 8px; border-radius: 16px; background: var(--color-surface); }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.grid--3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.btn { min-height: 44px; padding: 8px 10px; border: 0; border-radius: 12px; background: var(--color-navy); color: #fff; font-size: 13px;
  font-weight: 700; line-height: 1.2; text-align: center; }
.btn:disabled { opacity: .45; }
.btn--soft { background: var(--color-surface); color: var(--color-text); }
.btn--on { background: var(--color-primary); color: var(--color-on-primary); }
.lvlin { display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 700; }
.lvlin input { width: 72px; min-height: 40px; border-radius: 10px; border: 1.5px solid var(--color-line); padding: 0 8px; font: inherit; background: var(--color-bg); color: var(--color-text); }
@media (hover: hover) { .btn:not(:disabled):hover { filter: brightness(1.12); } }
</style>
