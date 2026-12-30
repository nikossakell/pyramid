<script setup lang="ts">
// Ρίζα: εφαρμόζει θέμα / μέγεθος κειμένου / κίνηση, δείχνει OfflineBanner, Toast, HelpSheet (M01) και M09.
// DevPanel (2026-12-22): μόνο σε ανάπτυξη (npm run dev ή DIAGNOSTICS=true), ποτέ στην κονσόλα.
// Στέλνει την ουρά εκτός σύνδεσης (μόνο καταγραφές από αναζήτηση) στην εκκίνηση και σε κάθε επανασύνδεση (S20α).
// Κέλυφος: σε expanded (≥ 1024) SideNav αριστερά σε κάθε οθόνη με token εκτός από την κάμερα και τις δημόσιες
// (S01, S02, S19, S20β, S21)· το OfflineBanner μένει πάνω από το περιεχόμενο, όχι πάνω από το SideNav.
// Ρολόι (2026-12-17): στην εκκίνηση και όταν η εφαρμογή ξαναγίνεται ορατή διαβάζει το GET /clock (ζώνη και ώρα του
// server, lib/dates)· κάθε λεπτό ελέγχει αν άλλαξε η μέρα (μεσάνυχτα ώρας Ελλάδας) και τότε ξαναφορτώνει τα σημερινά.
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import { useUiStore } from '@/stores/ui'
import { useAuthStore } from '@/stores/auth'
import { useQueueStore } from '@/stores/queue'
import { useBreakpoint } from '@/composables/useBreakpoint'
import OfflineBanner from '@/components/ui/OfflineBanner.vue'
import ToastHost from '@/components/ui/ToastHost.vue'
import SideNav, { type NavKey } from '@/components/ui/SideNav.vue'
import HelpSheet from '@/components/modals/HelpSheet.vue'
import SessionExpired from '@/components/modals/SessionExpired.vue'
import DiagnosticsPanel from '@/components/ui/DiagnosticsPanel.vue'
import DevPanel from '@/components/dev/DevPanel.vue'
import { useDiagnosticsStore } from '@/stores/diagnostics'
import { useMealsStore } from '@/stores/meals'
import { useGameStore } from '@/stores/game'
import { subjectOf } from '@/lib/jwt'
import { syncClock } from '@/lib/dates'

const ui = useUiStore()
const auth = useAuthStore()
const queue = useQueueStore()
const route = useRoute()
const diag = useDiagnosticsStore()
const { isExpanded } = useBreakpoint()

const NAV_BY_ROUTE: Record<string, NavKey> = {
  today: 'today', log: 'today', history: 'history', meal: 'history', chat: 'chat', cards: 'cards', 'cards-levels': 'cards', 'cards-mine': 'cards',
  profile: 'profile', privacy: 'profile', about: 'profile', analysis: 'log', confirm: 'log', text: 'log', search: 'log', saved: 'log',
  categories: 'categories', category: 'categories',
}
const showNav = computed(() => isExpanded.value && auth.isLoggedIn && !route.meta.public && route.name !== 'camera' && !route.meta.immersive)
const navActive = computed<NavKey>(() => NAV_BY_ROUTE[String(route.name ?? '')] ?? 'none')

async function flushQueue(): Promise<void> {
  if (!auth.isLoggedIn || !queue.entries.length) return
  await queue.flush()                                   // τα toasts για όσα απορρίφθηκαν τα δίνει το ίδιο το store
}

const meals = useMealsStore()
function checkDay(): void {
  if (meals.checkDay() && auth.isLoggedIn) meals.loadToday().catch(() => {})
}
async function onVisible(): Promise<void> {
  if (document.visibilityState !== 'visible') return
  await syncClock()
  checkDay()
}
let dayTimer: ReturnType<typeof setInterval> | null = null

onMounted(() => {
  ui.applyPreferences()
  flushQueue()
  syncClock().then(checkDay)
  dayTimer = setInterval(checkDay, 60_000)
  document.addEventListener('visibilitychange', onVisible)
})
onBeforeUnmount(() => {
  if (dayTimer) clearInterval(dayTimer)
  document.removeEventListener('visibilitychange', onVisible)
})
watch(() => route.fullPath, () => ui.routeChanged())
watch(() => ui.online, (on) => { if (on) { flushQueue(); game.flush() } })
// Fridge Fight: το τοπικό παιχνίδι είναι του συμμετέχοντα της συνεδρίας· όσα άνοιξαν εκτός σύνδεσης στέλνονται τώρα.
const game = useGameStore()
watch(() => auth.token, (t) => { game.useParticipant(t ? subjectOf(t) : null); if (t) game.flush() }, { immediate: true })
// Διαγνωστικά ανάπτυξης: ενεργά μόνο αν ο server απαντά στο /diagnostics (DIAGNOSTICS=true)
watch(() => auth.isLoggedIn, (on) => { if (on) diag.load() }, { immediate: true })
// Μετά από νέα είσοδο (π.χ. μετά το M09) στέλνεται ό,τι έμεινε στην ουρά του ίδιου συμμετέχοντα
watch(() => auth.isLoggedIn, (on, was) => { if (on && !was) flushQueue() })
</script>

<template>
  <div class="app" :class="{ 'app--nav': showNav }">
    <SideNav v-if="showNav" :active="navActive" />
    <div class="app__page">
      <OfflineBanner :text="route.meta.offlineText" />
      <RouterView />
    </div>
  </div>
  <ToastHost />
  <HelpSheet />
  <SessionExpired />
  <DiagnosticsPanel />
  <DevPanel v-if="!route.meta.console" />
</template>
