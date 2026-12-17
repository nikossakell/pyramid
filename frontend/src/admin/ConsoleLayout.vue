<script setup lang="ts">
// Κέλυφος της κονσόλας: πλοήγηση ανά ρόλο, label + ρόλος (GET /admin/me), προειδοποίηση πριν τη λήξη, Έξοδος.
// Τέλος συνεδρίας (Έξοδος, λήξη, 401) → S02.
// Κινητό: το μενού είναι μία γραμμή με οριζόντια κύλιση (scroll-snap)· σε κάθε αλλαγή σελίδας το επιλεγμένο link
// έρχεται στο κέντρο, και σβησμένες άκρες δείχνουν ότι υπάρχουν κι άλλα links αριστερά / δεξιά.
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { CONSOLE_TITLE, NAV, ROLE_LABEL, SESSION_WARNING } from './copy'
import { adminApi } from './api'
import { canSee } from './guard'
import { useConsoleSession } from './session'
import './console.css'

const session = useConsoleSession()
const router = useRouter()
const route = useRoute()
/** Η σελίδα μιας ειδοποίησης ανήκει στις «Ειδοποιήσεις» (το link μένει επιλεγμένο). */
const onAlertPage = (name: string) => name === 'console-alerts' && route.name === 'console-alert'
const label = ref<string | null>(null)
const nav = ref<HTMLElement | null>(null)
const more = ref({ left: false, right: false })

function updateEdges(): void {
  const el = nav.value
  if (!el) return
  more.value = { left: el.scrollLeft > 2, right: el.scrollLeft + el.clientWidth < el.scrollWidth - 2 }
}
function reducedMotion(): boolean {
  return !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
}
/** Κενό στις άκρες ώστε και το πρώτο / τελευταίο link να φτάνει στο κέντρο (μόνο όταν η γραμμή κυλά). */
function fitEdges(): void {
  const el = nav.value
  const links = el?.querySelectorAll<HTMLElement>('.nav__link')
  if (!el || !links?.length) return
  el.style.paddingLeft = ''
  el.style.paddingRight = ''
  const scrolls = window.matchMedia?.('(max-width: 899.98px)').matches ?? true
  if (!scrolls || el.scrollWidth <= el.clientWidth) return
  const pad = (w: number) => `${Math.max(16, Math.round((el.clientWidth - w) / 2))}px`
  el.style.paddingLeft = pad(links[0].offsetWidth)
  el.style.paddingRight = pad(links[links.length - 1].offsetWidth)
}
/** Το επιλεγμένο link στο κέντρο της γραμμής (μόνο οριζόντια: η σελίδα δεν κυλά). */
async function centerActive(instant = false): Promise<void> {
  await nextTick()
  fitEdges()
  const el = nav.value
  const link = el?.querySelector<HTMLElement>('.nav__link--on')
  if (!el || !link || el.scrollWidth <= el.clientWidth) { updateEdges(); return }
  const left = link.offsetLeft - (el.clientWidth - link.offsetWidth) / 2
  if (typeof el.scrollTo === 'function') el.scrollTo({ left, behavior: instant || reducedMotion() ? 'auto' : 'smooth' })
  updateEdges()
}
watch(() => route.name, () => centerActive())
const onResize = () => centerActive(true)
onMounted(() => { centerActive(true); window.addEventListener('resize', onResize) })
onBeforeUnmount(() => window.removeEventListener('resize', onResize))

const links = [
  { name: 'console-alerts', text: NAV.alerts },
  { name: 'console-system', text: NAV.system },
  { name: 'console-suspensions', text: NAV.suspensions },
  { name: 'console-withdrawals', text: NAV.withdrawals },
] as const

onMounted(async () => {
  try { label.value = (await adminApi.me()).label } catch { /* 401: η συνεδρία τελειώνει από το api.ts */ }
})
watch(() => session.active, (on) => { if (!on) router.replace({ name: 'login' }) })

function logout(): void {
  session.end('logout')
}
</script>

<template>
  <div class="console">
    <header class="bar">
      <div class="bar__top">
        <strong class="title">{{ CONSOLE_TITLE }}</strong>
        <span class="who" data-test="who">{{ label }} · {{ session.role ? ROLE_LABEL[session.role] : '' }}</span>
        <button type="button" class="out" @click="logout">{{ NAV.logout }}</button>
      </div>
      <nav ref="nav" class="nav" :class="{ 'nav--more-left': more.left, 'nav--more-right': more.right }" aria-label="Κονσόλα"
           @scroll.passive="updateEdges">
        <template v-for="l in links" :key="l.name">
          <RouterLink v-if="canSee(l.name, session.role)" :to="{ name: l.name }" class="nav__link" active-class="nav__link--on"
                      :class="{ 'nav__link--on': onAlertPage(l.name) }">{{ l.text }}</RouterLink>
        </template>
      </nav>
    </header>
    <main class="main">
      <div v-if="session.warning" class="notice" role="status" data-test="expiry-warning">{{ SESSION_WARNING(session.minutesLeft) }}</div>
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
/* Κεφαλίδα με ελαφριά σκιά (sticky στον υπολογιστή· στο κινητό κυλά, για να μένει χώρος στις ειδοποιήσεις). Κινητό:
   τίτλος + Έξοδος πάνω, μενού από κάτω (σε δύο γραμμές αν δεν χωρά).
   Υπολογιστής (≥ 900): όλα σε μία γραμμή. Το ενεργό link αλλάζει μόνο φόντο και υπογράμμιση, όχι βάρος γραμμάτων:
   κανένα link δεν αλλάζει πλάτος όταν επιλέγεται. */
.bar { position: relative; z-index: 10; background: var(--c-dark); color: #fff; padding: 8px 16px 0;
  box-shadow: 0 2px 4px -1px rgba(0, 0, 0, .18), 0 6px 16px -6px rgba(0, 0, 0, .35); }
.bar__top { display: flex; align-items: center; gap: 12px; min-height: 48px; }
.title { flex: 1; min-width: 0; font-size: 17px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.who { color: #d0d7de; font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 40%; }
.out { flex: none; background: transparent !important; color: #fff; border-color: #6e7781 !important; }
.out:hover { background: var(--c-dark-2) !important; }
/* Κινητό: μία γραμμή, οριζόντια κύλιση με snap στο κέντρο· σβησμένες άκρες όταν υπάρχουν κι άλλα links */
.nav { display: flex; flex-wrap: nowrap; gap: 4px; margin: 4px -16px 0; padding: 0 16px; overflow-x: auto; overscroll-behavior-x: contain;
  position: relative; scroll-snap-type: x mandatory; scrollbar-width: none; -webkit-overflow-scrolling: touch; }
.nav::-webkit-scrollbar { display: none; }
.nav--more-right { mask-image: linear-gradient(to right, #000 calc(100% - 40px), transparent); }
.nav--more-left { mask-image: linear-gradient(to left, #000 calc(100% - 40px), transparent); }
.nav--more-left.nav--more-right { mask-image: linear-gradient(to right, transparent, #000 40px, #000 calc(100% - 40px), transparent); }
.nav__link { flex: none; scroll-snap-align: center; display: inline-flex; align-items: center; min-height: 44px; padding: 0 10px; color: #d0d7de; text-decoration: none;
  font-weight: 600; border-radius: 8px 8px 0 0; box-shadow: inset 0 -3px 0 transparent; white-space: nowrap; }
.nav__link:hover { color: #fff; background: var(--c-dark-2); }
.nav__link--on { color: #fff; background: var(--c-dark-2); box-shadow: inset 0 -3px 0 #f0b429; }
.main { padding: 16px 16px 48px; max-width: 1200px; margin: 0 auto; }
@media (max-width: 479.98px) { .who { display: none; } }
@media (min-width: 900px) {
  .bar { position: sticky; top: 0; display: flex; align-items: center; gap: 24px; padding: 0 24px; }
  .bar__top { display: contents; }
  .title { flex: none; order: 0; }
  .nav { order: 1; flex: 1; margin: 0; padding: 0; overflow: visible; scroll-snap-type: none; mask-image: none !important;
    align-self: stretch; align-items: flex-end; }
  .nav__link { min-height: 56px; padding: 0 14px; border-radius: 0; }
  .who { order: 2; max-width: 280px; }
  .out { order: 3; }
  .main { padding: 28px 24px 64px; }
}
</style>
