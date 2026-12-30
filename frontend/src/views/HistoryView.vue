<script setup lang="ts">
// S12 Ιστορικό (ΑΛΛΑΞΕ) · κατεύθυνση Β «Άλμπουμ»: κάθε μέρα μια σελίδα, τα γεύματα με τα αυτοκόλλητά τους. Χωρίς γραφήματα θρεπτικών. Προβολή Ημέρα / Εβδομάδα, κενή μέρα ουδέτερη (ποτέ κόκκινο),
// ένδειξη «ολοκληρωμένη μέρα» (εικονίδιο ημερολογίου με ✓, με εξήγηση: τουλάχιστον 2 γεύματα) όταν η μέρα τελείωσε
// πλήρης (mockups_delta §1), κενό ιστορικό → C26. API: GET /meals, GET /days. 2026-12-17: χωρίς ένδειξη φόρτωσης· τα
// εύρη που φορτώθηκαν πρόσφατα δεν ξαναζητούνται (meals store), άρα η αλλαγή Ημέρα / Εβδομάδα δεν φορτώνει ξανά. Τα
// εικονίδια ομάδων ανοίγουν την οθόνη της κατηγορίας.
// expanded: η εβδομάδα ως 7 στήλες (ημέρες) με τα γεύματα ως κάρτες μέσα στη στήλη· κλικ σε γεύμα → πάνελ λεπτομέρειας
// δεξιά (MealDetail) αντί για νέα σελίδα. Σε compact/medium μένει η σημερινή λίστα και η πλοήγηση στο S12β.
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'
import AppFooter from '@/components/ui/AppFooter.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Icon from '@/components/ui/Icon.vue'
import MealDetail from '@/components/history/MealDetail.vue'
import CompleteDayBadge from '@/components/history/CompleteDayBadge.vue'
import FoodSticker from '@/components/album/FoodSticker.vue'
import { ApiError } from '@/api/client'
import { slotLabel, type Meal } from '@/api/meals'
import { addDays, longDate, shortDate, weekdayName, weekStart } from '@/lib/dates'
import { useBreakpoint } from '@/composables/useBreakpoint'
import { useMealsStore } from '@/stores/meals'
import { useQueueStore } from '@/stores/queue'
import { useUiStore } from '@/stores/ui'

const router = useRouter()
const meals = useMealsStore()
const queue = useQueueStore()
const ui = useUiStore()
const { isExpanded } = useBreakpoint()

const view = ref<'day' | 'week'>('week')
const anchor = ref(meals.today)                       // ημέρα (προβολή Ημέρα) ή οποιαδήποτε ημέρα της εβδομάδας
const selectedId = ref<string | null>(null)           // expanded: γεύμα στο πάνελ δεξιά

const start = computed(() => (view.value === 'week' ? weekStart(anchor.value) : anchor.value))
const end = computed(() => (view.value === 'week' ? addDays(start.value, 6) : anchor.value))
const canForward = computed(() => end.value < meals.today)
const thisWeek = computed(() => weekStart(anchor.value) === weekStart(meals.today))
const rangeLabel = computed(() => {
  if (view.value === 'day') return anchor.value === meals.today ? 'Σήμερα' : longDate(anchor.value)
  if (thisWeek.value) return 'Αυτή η εβδομάδα'
  return weekStart(anchor.value) === weekStart(addDays(meals.today, -7)) ? 'Προηγούμενη εβδομάδα' : `${longDate(start.value)} – ${longDate(end.value)}`
})

function dayInfo(iso: string) {
  const future = iso > meals.today
  const list = future ? [] : [...meals.mealsOn(iso)].sort((a, b) => (a.created_at < b.created_at ? -1 : 1))
  const pending = future ? [] : queue.pending.filter((p) => p.day === iso)
  const codes = new Set<string>()
  for (const m of list) for (const i of m.items) if (i.food_group) codes.add(i.food_group)
  return { iso, future, meals: list, pending, groups: meals.shownGroups.filter((g) => codes.has(g.code)), completed: !future && meals.dayCompleted(iso) }
}
const days = computed(() => {
  const out = []
  for (let iso = start.value; iso <= end.value && iso <= meals.today; iso = addDays(iso, 1)) out.push(dayInfo(iso))
  return out.reverse()                                 // η πιο πρόσφατη πρώτη
})
/** expanded, εβδομάδα: και οι 7 ημέρες με τη σειρά τους· οι μελλοντικές ουδέτερες. */
const columns = computed(() => Array.from({ length: 7 }, (_, i) => dayInfo(addDays(start.value, i))))
const empty = computed(() => meals.loadedAt !== null && meals.meals.length === 0 && !queue.pending.length)
const selectedMeal = computed<Meal | null>(() => meals.meals.find((m) => m.meal_id === selectedId.value) ?? null)
const weekGrid = computed(() => isExpanded.value && view.value === 'week' && !empty.value)

async function load(force = false): Promise<void> {
  try {
    await meals.loadRange(start.value, end.value < meals.today ? end.value : meals.today, force)
  } catch (e) {
    if (!(e instanceof ApiError && (e.status === 0 || e.status === 401 || e.status === 403))) ui.toast('Δεν φορτώθηκε το ιστορικό. Δοκίμασε ξανά σε λίγο.', 'error')
  }
}
function move(n: number): void { anchor.value = addDays(anchor.value, view.value === 'week' ? 7 * n : n) }
function colTitle(iso: string): string { return weekdayName(iso) }
const tilt = (n: number) => (n % 2 ? 5 : -6)
/** Στήλη εβδομάδας: μόνο ημέρα και μήνας (ο τίτλος έχει ήδη την ημέρα της εβδομάδας). */
function colDate(iso: string): string { return shortDate(iso) }

onMounted(() => load())
watch([start, end], () => load())
watch(() => ui.online, (on) => { if (on) load(true) })
watch(selectedMeal, (m) => { if (!m) selectedId.value = null })
// 1024–1279 το πάνελ είναι κάτω από την εβδομάδα: φέρ' το στην οθόνη και δώσε του εστίαση (πληκτρολόγιο, αναγνώστες οθόνης)
const panelEl = ref<HTMLElement | null>(null)
watch(selectedId, async (id) => {
  if (!id || !panelEl.value) return
  await nextTick()
  if (window.innerWidth < 1280) panelEl.value.scrollIntoView({ block: 'start', behavior: ui.reduceMotion ? 'auto' : 'smooth' })
  panelEl.value.focus({ preventScroll: true })
})
</script>

<template>
  <div class="screen history">
    <TopBar title="Ιστορικό" />
    <div class="subnav">
      <div class="tabs" role="tablist" aria-label="Προβολή">
        <button type="button" role="tab" class="tab" :aria-selected="view === 'day'" @click="view = 'day'">Ημέρα</button>
        <button type="button" role="tab" class="tab" :aria-selected="view === 'week'" @click="view = 'week'">Εβδομάδα</button>
      </div>
    </div>
    <main class="screen__body body" :class="{ 'body--panel': isExpanded && !empty, 'body--empty': empty }">
      <!-- κενό ιστορικό (C26): η πρώτη σελίδα του άλμπουμ -->
      <section v-if="empty" class="first">
        <div class="holes" aria-hidden="true"><span v-for="r in [-7, 3, -2]" :key="r" :style="{ transform: `rotate(${r}deg)` }" /></div>
        <h2 class="t-display">Η πρώτη σελίδα<br>σε περιμένει</h2>
        <p class="t-body muted">Κάθε γεύμα που καταγράφεις γίνεται αυτοκόλλητο σε αυτή τη σελίδα. Με φωτογραφία, κείμενο ή αναζήτηση.</p>
        <button type="button" class="cta pressable" @click="router.push('/log')"><Icon name="plus" :size="22" :stroke="3" />Κατέγραψε ένα γεύμα</button>
      </section>

      <div v-else class="main">
        <div class="rangenav">
          <button type="button" class="navbtn pressable" :aria-label="view === 'week' ? 'Προηγούμενη εβδομάδα' : 'Προηγούμενη ημέρα'" @click="move(-1)"><Icon name="back" :size="22" :stroke="2.4" /></button>
          <span class="range" aria-live="polite">{{ rangeLabel }}</span>
          <button type="button" class="navbtn pressable" :disabled="!canForward" :aria-label="view === 'week' ? 'Επόμενη εβδομάδα' : 'Επόμενη ημέρα'" @click="move(1)"><Icon name="chevron" :size="22" :stroke="2.4" /></button>
        </div>

        <!-- expanded, εβδομάδα: 7 στήλες-σελίδες -->
        <div v-if="weekGrid" class="week" role="list" aria-label="Ημέρες της εβδομάδας">
          <section v-for="d in columns" :key="d.iso" class="col" :class="{ 'col--today': d.iso === meals.today, 'col--quiet': d.future || (!d.meals.length && !d.pending.length) }" role="listitem" :aria-label="longDate(d.iso)">
            <div class="colhead">
              <span class="caps coltitle">{{ colTitle(d.iso) }}</span>
              <span class="t-caption muted">{{ d.iso === meals.today ? 'σήμερα' : colDate(d.iso) }}</span>
              <CompleteDayBadge v-if="d.completed" class="done" :size="18" />
              <span v-if="d.groups.length" class="gicons" :aria-label="`Ομάδες: ${d.groups.map((g) => g.label_el.toLowerCase()).join(', ')}`">
                <RouterLink v-for="g in d.groups" :key="g.code" :to="{ name: 'category', params: { code: g.code } }" class="gico" :title="g.label_el" :aria-label="`${g.label_el}: δες την κατηγορία`"><Icon :name="g.code" :size="14" :stroke="2.2" /></RouterLink>
              </span>
            </div>
            <template v-if="d.meals.length || d.pending.length">
              <button v-for="m in d.meals" :key="m.meal_id" type="button" class="mealcard pressable" :class="{ 'mealcard--on': m.meal_id === selectedId }" :aria-pressed="m.meal_id === selectedId" @click="selectedId = m.meal_id">
                <span class="thumbs" aria-hidden="true">
                  <FoodSticker v-for="(it, n) in m.items.slice(0, 3)" :key="it.food_id" :name="it.name_el" :group="it.food_group" :size="32" :tilt="tilt(n)" />
                </span>
                <span class="slot">{{ slotLabel(m.meal_slot) }}</span>
                <span class="cardnames">{{ m.items.map((i) => i.name_el).join(', ') }}</span>
              </button>
              <div v-for="(p, i) in d.pending" :key="i" class="mealcard mealcard--queued">
                <span class="slot">{{ slotLabel(p.slot) }}</span>
                <span class="cardnames">{{ p.names.join(', ') }} · σε αναμονή αποστολής</span>
              </div>
            </template>
            <span v-else-if="!d.future" class="t-caption muted">Καμία καταγραφή</span>
          </section>
        </div>

        <!-- compact/medium (και η προβολή Ημέρα): κάθε μέρα μια σελίδα -->
        <template v-else>
          <section v-for="d in days" :key="d.iso" class="day" :class="{ 'day--quiet': !d.meals.length && !d.pending.length }" :aria-label="longDate(d.iso)">
            <div class="dayhead">
              <span class="caps daytitle">{{ weekdayName(d.iso) }}</span>
              <small v-if="d.iso === meals.today && view === 'week'">σήμερα</small>
              <CompleteDayBadge v-if="d.completed" class="done" />
              <span v-if="d.groups.length" class="gicons" :aria-label="`Ομάδες: ${d.groups.map((g) => g.label_el.toLowerCase()).join(', ')}`">
                <RouterLink v-for="g in d.groups" :key="g.code" :to="{ name: 'category', params: { code: g.code } }" class="gico" :title="g.label_el" :aria-label="`${g.label_el}: δες την κατηγορία`"><Icon :name="g.code" :size="15" :stroke="2.2" /></RouterLink>
              </span>
              <small v-if="!d.meals.length && !d.pending.length" class="none">Καμία καταγραφή</small>
            </div>
            <template v-for="m in d.meals" :key="m.meal_id">
              <component :is="isExpanded ? 'button' : RouterLink" v-bind="isExpanded ? { type: 'button', 'aria-pressed': m.meal_id === selectedId } : { to: { name: 'meal', params: { id: m.meal_id } } }"
                         class="meal pressable" :class="{ 'meal--on': isExpanded && m.meal_id === selectedId }" @click="isExpanded && (selectedId = m.meal_id)">
                <span class="mt"><b>{{ slotLabel(m.meal_slot) }}</b><span>{{ m.items.map((i) => i.name_el).join(', ') }}</span></span>
                <span class="thumbs" aria-hidden="true">
                  <FoodSticker v-for="(it, n) in m.items.slice(0, 3)" :key="it.food_id" :name="it.name_el" :group="it.food_group" :size="40" :tilt="tilt(n)" />
                </span>
                <Icon name="chevron" :size="18" :stroke="2.2" />
              </component>
            </template>
            <div v-for="(p, i) in d.pending" :key="i" class="meal meal--queued">
              <span class="mt"><b>{{ slotLabel(p.slot) }}</b><span>{{ p.names.join(', ') }} · σε αναμονή αποστολής</span></span>
              <Icon name="clock" :size="18" />
            </div>
          </section>
        </template>
      </div>

      <!-- expanded: πάνελ λεπτομέρειας δεξιά -->
      <aside v-if="isExpanded && !empty" ref="panelEl" class="panel" tabindex="-1" aria-label="Λεπτομέρεια γεύματος">
        <MealDetail v-if="selectedMeal" :key="selectedMeal.meal_id" :meal="selectedMeal" heading @deleted="selectedId = null" />
        <EmptyState v-else icon="history" text="Διάλεξε ένα γεύμα για να δεις τι είχε." />
      </aside>
    </main>
    <AppFooter />
    <BottomNav active="history" />
  </div>
</template>

<style scoped>
/* Ημέρα / Εβδομάδα: δικό τους υπο-μενού κάτω από την TopBar (που μένει ίδια με όλες τις οθόνες), σε πιο ανοιχτό navy
   ώστε να μη διαβάζεται σαν ψηλότερη κεφαλίδα. Sticky αμέσως κάτω από την TopBar. */
.subnav { flex: none; position: sticky; top: calc(var(--safe-top) + 56px); z-index: 19; background: var(--color-navy-2); color: #fff; }
.tabs { display: flex; gap: 22px; padding: 0 16px; }
@media (min-width: 600px) and (max-width: 1023.98px) { .tabs { max-width: var(--content-max-medium); margin: 0 auto; } }
.tab { position: relative; height: 46px; border: 0; background: transparent; color: var(--color-on-navy-muted); font-weight: 700; font-size: calc(15px * var(--text-scale)); padding: 0 2px; }
.tab[aria-selected='true'] { color: #fff; }
.tab[aria-selected='true']::after { content: ''; position: absolute; left: 0; right: 0; bottom: -1px; height: 4px; border-radius: 4px 4px 0 0; background: var(--color-primary); }

.body { gap: 10px; padding: 8px 16px 20px; background: var(--color-bg-alt); }
.main { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
/* όχι «.nav»: τα scoped styles πιάνουν και τη ρίζα του BottomNav (<nav class="nav">) */
.rangenav { display: flex; align-items: center; justify-content: space-between; }
.navbtn { width: 44px; height: 44px; border: 0; background: transparent; color: inherit; border-radius: 999px; display: flex; align-items: center; justify-content: center; }
.navbtn:disabled { color: var(--color-absent); }
.range { font-weight: 800; font-size: calc(16px * var(--text-scale)); display: inline-flex; align-items: center; gap: 8px; }

/* σελίδα ημέρας */
.day { display: flex; flex-direction: column; border-radius: 18px; background: var(--color-bg); box-shadow: 0 0 0 1.5px var(--color-line); overflow: hidden; }
.dayhead { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 12px 12px 10px 14px; }
.daytitle { font-size: calc(26px * var(--text-scale)); line-height: 1; padding-top: 2px; }
.dayhead small { font-weight: 700; font-size: calc(13px * var(--text-scale)); color: var(--color-text-muted); }
.dayhead .none { margin-left: auto; font-weight: 600; }
/* ολοκληρωμένη μέρα: εικονίδιο ημερολογίου με ✓ σε κύκλο στο χρώμα του κειμένου (αντεστραμμένο), ώστε να ξεχωρίζει από
   τα πράσινα εικονίδια ομάδων και να διαβάζεται σε φωτεινό και σκοτεινό θέμα */
.done { margin-left: auto; }
.gicons { display: flex; gap: 4px; flex-wrap: wrap; margin-left: auto; }
.done + .gicons { margin-left: 0; }
.gico { width: 26px; height: 26px; border-radius: 8px; background: var(--color-positive); color: #fff; display: inline-flex; align-items: center; justify-content: center; text-decoration: none; }
@media (hover: hover) { .gico:hover { filter: brightness(1.08); } }
.day--quiet { background: var(--color-surface); box-shadow: none; }
.day--quiet .daytitle { font-size: calc(22px * var(--text-scale)); }
.meal { min-height: 64px; display: grid; grid-template-columns: minmax(0, 1fr) auto 18px; align-items: center; gap: 10px; padding: 8px 12px 8px 14px; border: 0; border-top: 1px solid var(--color-surface); background: transparent; color: inherit; text-decoration: none; text-align: left; width: 100%; }
.meal--on { background: var(--color-navy); color: #fff; }
.meal--on .mt span { color: var(--color-on-navy-muted); }
.meal--queued { grid-template-columns: minmax(0, 1fr) 18px; color: var(--color-text-muted); }
@media (hover: hover) { .meal:not(.meal--on):not(.meal--queued):hover { background: var(--color-bg-alt); filter: none; } }
.mt { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.mt b { font-weight: 800; font-size: calc(15px * var(--text-scale)); line-height: 1.15; }
.mt span { font-weight: 500; font-size: calc(13.5px * var(--text-scale)); line-height: 1.25; color: var(--color-text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.thumbs { display: flex; padding-left: 10px; }
.thumbs > * { margin-left: -10px; }

/* κενό ιστορικό */
.body--empty { justify-content: center; }
.first { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; gap: 14px; max-width: 420px; margin: 0 auto; width: 100%; }
.holes { display: flex; gap: 10px; margin-bottom: 6px; }
.holes span { width: 84px; height: 104px; border-radius: 16px; border: 3px dashed var(--color-line); }
.first .t-body { max-width: 34ch; text-wrap: pretty; }
.cta { min-height: 58px; width: 100%; margin-top: 6px; border-radius: 16px; border: 0; background: var(--color-primary); color: var(--color-on-primary); font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(23px * var(--text-scale)); line-height: 1; display: flex; align-items: center; justify-content: center; gap: 8px; }

/* expanded: 7 στήλες-σελίδες. 1024–1279: το πάνελ κάτω από την εβδομάδα· ≥ 1280: αριστερά (8), δεξιά (4) sticky πάνελ. */
@media (min-width: 1024px) {
  .subnav { top: var(--header-height); }
  .tabs { max-width: var(--content-max-expanded); margin: 0 auto; padding: 0 32px; }
  .body { padding-top: 16px; padding-bottom: 40px; }
  .body--panel { display: grid; grid-template-columns: minmax(0, 1fr); gap: 24px; align-items: start; }
  .panel { scroll-margin-top: 16px; outline: none; border-radius: 20px; padding: 20px 18px; background: var(--color-bg); box-shadow: 0 0 0 1.5px var(--color-line), 0 18px 30px -24px rgba(13, 18, 32, 0.5); }
  .week { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
  .col { display: flex; flex-direction: column; gap: 8px; border-radius: 16px; padding: 10px 8px; min-height: 260px; min-width: 0; background: var(--color-bg); box-shadow: 0 0 0 1.5px var(--color-line); }
  .col--today { box-shadow: 0 0 0 2.5px var(--color-navy); }
  .col--quiet { background: var(--color-surface); box-shadow: none; }
  .col--today.col--quiet { box-shadow: 0 0 0 2.5px var(--color-navy); }
  .colhead { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; padding: 2px 2px 8px; border-bottom: 1px solid var(--color-surface); }
  .col--quiet .colhead { border-color: var(--color-line); }
  .coltitle { font-size: calc(20px * var(--text-scale)); line-height: 1; overflow-wrap: anywhere; }
  .colhead .done { margin-left: 0; }
  .colhead .done :deep(.done) { width: 26px; height: 26px; }
  .colhead .gicons { margin-left: 0; }
  .colhead .gico { width: 22px; height: 22px; border-radius: 7px; }
  .mealcard { display: flex; flex-direction: column; gap: 3px; width: 100%; border: 0; border-radius: 12px; background: var(--color-bg-alt); color: inherit; padding: 8px; text-align: left; min-height: 44px; }
  .mealcard--on { background: var(--color-navy); color: #fff; }
  .mealcard--on .cardnames { color: var(--color-on-navy-muted); -webkit-line-clamp: unset; }
  .mealcard--queued { background: transparent; box-shadow: inset 0 0 0 1.5px var(--color-line); }
  .mealcard .thumbs { padding: 2px 0 4px 10px; }
  .mealcard .thumbs > * { margin-left: -9px; }
  .mealcard .slot { font-weight: 800; font-size: calc(13px * var(--text-scale)); overflow-wrap: anywhere; hyphens: auto; }
  .cardnames { font-size: calc(12px * var(--text-scale)); line-height: 1.3; color: var(--color-text-muted); overflow-wrap: anywhere; hyphens: auto; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
  @media (hover: hover) { .mealcard:not(.mealcard--on):not(.mealcard--queued):hover { background: var(--color-surface); filter: none; } }
}
@media (min-width: 1280px) {
  .body--panel { grid-template-columns: repeat(12, minmax(0, 1fr)); }
  .main { grid-column: 1 / span 8; }
  .panel { grid-column: 9 / span 4; position: sticky; top: 16px; }
}
</style>
