<script setup lang="ts">
// S08 Επιβεβαίωση και διόρθωση (ΚΡΑΤΑ · ΚΡΙΣΙΜΗ) · κατεύθυνση Β «Άλμπουμ»: ένα φαγητό τη φορά, σαν να κολλάς αυτοκόλλητα.
// R5: τίποτα δεν αποθηκεύεται χωρίς «Σωστό, αποθήκευσε». Χωρίς γραμμάρια. Μερίδα χωρίς προεπιλογή (mockups_delta §5).
// Γραμμή χωρίς αντιστοίχιση: έως 3 εναλλακτικές ή αναζήτηση (R6). Έως 10 τρόφιμα. POST /meals/confirm με client_meal_id
// (idempotent) και analysis_id. Εκτός σύνδεσης: μόνο καταγραφή από αναζήτηση (source=manual) μπαίνει στην ουρά.
// Compact/medium: εξώφυλλο με λωρίδα αυτοκόλλητων (τελεία = θέλει μερίδα), το τρέχον φαγητό σε μεγάλη θέση, σύρσιμο για
// επόμενο/προηγούμενο. Expanded: θέση | λεπτομέρειες | πάνελ «Σε αυτό το γεύμα» με το «Σωστό»· πλήκτρα 1·2·3 και ← →.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import Icon from '@/components/ui/Icon.vue'
import SlotPicker from '@/components/log/SlotPicker.vue'
import PortionSelector from '@/components/log/PortionSelector.vue'
import FoodSticker from '@/components/album/FoodSticker.vue'
import { ApiError, OFFLINE } from '@/api/client'
import { confirmMeal, PORTIONS, type Portion } from '@/api/meals'
import { useLogStore, type DraftItem } from '@/stores/log'
import { useMealsStore } from '@/stores/meals'
import { useQueueStore } from '@/stores/queue'
import { useUiStore } from '@/stores/ui'
import { useBreakpoint } from '@/composables/useBreakpoint'

const router = useRouter()
const log = useLogStore()
const meals = useMealsStore()
const queue = useQueueStore()
const ui = useUiStore()
const { isExpanded } = useBreakpoint()

const saving = ref(false)

/* ---------- ποιο φαγητό είναι μπροστά ---------- */
const cur = ref(firstIncomplete(0) ?? 0)
const dir = ref<1 | -1>(1)
const instant = ref(false)                       // πλοήγηση από πληκτρολόγιο: χωρίς κίνηση
let advanceTimer: number | undefined

const current = computed<DraftItem | null>(() => log.items[cur.value] ?? null)
watch(() => log.items.length, (n) => { if (cur.value > n - 1) cur.value = Math.max(0, n - 1) })

function needs(i: DraftItem): boolean { return !i.removed && (i.food_id === null || i.portion === null) }
/** Το επόμενο φαγητό που θέλει κάτι, ξεκινώντας από το `from` (με αναδίπλωση). */
function firstIncomplete(from: number): number | null {
  const n = log.items.length
  for (let k = 0; k < n; k++) { const i = (from + k) % n; if (needs(log.items[i])) return i }
  return null
}
const stage = ref<HTMLElement | null>(null)
let refocus = false                              // η εστίαση ήταν μέσα στο φαγητό που φεύγει → ξαναδώσ' την στο νέο
function go(i: number, opts: { keyboard?: boolean } = {}): void {
  window.clearTimeout(advanceTimer)
  if (i < 0 || i >= log.items.length) return
  if (i === cur.value) { focusCurrent(); return }
  refocus = !!stage.value?.contains(document.activeElement)
  instant.value = !!opts.keyboard
  dir.value = i > cur.value ? 1 : -1
  cur.value = i
}
/** Εστίαση στον τίτλο του τρέχοντος φαγητού (αναγνώστες οθόνης, πληκτρολόγιο) και φέρ' το στην οθόνη. */
function focusCurrent(): void {
  const el = stage.value?.querySelector<HTMLElement>('[data-focus-target]')
  if (!el) return
  el.focus({ preventScroll: true })
  el.scrollIntoView({ block: 'nearest', behavior: ui.prefs.reduceMotion ? 'auto' : 'smooth' })
}
function afterEnter(): void { if (refocus) { refocus = false; focusCurrent() } }

/* ---------- ενέργειες στο τρέχον ---------- */
function setPortion(it: DraftItem, p: Portion): void {
  const first = it.portion === null
  log.setPortion(it.key, p)
  // Μόλις συμπληρωθεί ένα φαγητό, πάμε μόνοι μας στο επόμενο που θέλει μερίδα (όχι σε διόρθωση ήδη συμπληρωμένου).
  if (!first || isExpanded.value) return
  const next = firstIncomplete(cur.value + 1)
  if (next !== null && next !== cur.value) advanceTimer = window.setTimeout(() => go(next), 280)
}
function removeCurrent(): void { if (current.value) log.remove(current.value.key) }
function searchFor(it?: DraftItem): void {
  router.push({ name: 'search', query: it ? { from: 'confirm', replace: String(it.key) } : { from: 'confirm' } })
}

const hint = computed(() => {
  if (log.active.length === 0) return 'Πρόσθεσε τουλάχιστον ένα φαγητό για να αποθηκευτεί'
  if (log.unresolved.length) return `Διάλεξε ή αφαίρεσε το «${log.unresolved[0].name_el}» για να αποθηκευτεί`
  if (log.withoutPortion.length) return `Διάλεξε μερίδα για «${log.withoutPortion[0].name_el}»`
  return ''
})
const lastRemoved = computed(() => [...log.items].reverse().find((i) => i.removed) ?? null)

function status(it: DraftItem): string {
  if (it.removed) return 'αφαιρέθηκε'
  if (it.food_id === null) return 'δεν βρέθηκε'
  if (it.portion === null) return 'θέλει μερίδα'
  return `${PORTIONS.find((p) => p.value === it.portion)?.label.toLowerCase()} μερίδα`
}
const showYou = (it: DraftItem) => !it.ai_suggested && log.source !== 'manual'

/* ---------- αποθήκευση ---------- */
function groupsOf(): string[] {
  const set = new Set<string>()
  for (const i of log.active) if (i.food_group) set.add(i.food_group)
  return meals.shownGroups.filter((g) => set.has(g.code)).map((g) => g.code)
}

async function onCta(): Promise<void> {
  if (saving.value) return
  if (!log.canSave) {                              // το κουμπί λέει τι λείπει· πατώντας το, πας εκεί
    const i = firstIncomplete(0)
    if (i !== null) { refocus = true; go(i); if (i === cur.value) focusCurrent() }
    return
  }
  saving.value = true
  const body = log.body()
  try {
    const res = await confirmMeal(body)
    meals.loadToday().catch(() => {})
    router.replace({ name: 'saved', query: { slot: res.meal_slot, groups: res.food_groups.join(',') } })
  } catch (e) {
    if (e instanceof ApiError && e.status === OFFLINE && body.source === 'manual') {
      queue.enqueue({ body, names: log.active.map((i) => i.name_el), groups: groupsOf() })
      router.replace({ name: 'saved', query: { slot: body.meal_slot, groups: groupsOf().join(','), queued: '1' } })
    } else if (e instanceof ApiError && e.status === OFFLINE) {
      ui.toast('Δεν στάλθηκε. Έλεγξε τη σύνδεση και πάτα ξανά «Σωστό, αποθήκευσε».', 'error')
    } else if (e instanceof ApiError && e.status === 409) {
      ui.toast('Αυτή η καταγραφή δεν στάλθηκε. Γράψ’ τη ξανά.', 'error')
      cancel()
    } else if (!(e instanceof ApiError && (e.status === 401 || e.status === 403))) {
      ui.toast('Κάτι πήγε στραβά. Δοκίμασε ξανά σε λίγο.', 'error')
    }
  } finally {
    saving.value = false
  }
}

function cancel(): void {
  log.start()
  router.replace({ name: 'today' })
}

/* ---------- σύρσιμο (compact/medium): ταχύτητα > 0.11 ή απόσταση > 64 ---------- */
let sx = 0, sy = 0, st = 0, tracking = false
function onDown(e: PointerEvent): void {
  if (!e.isPrimary || e.pointerType === 'mouse') return
  tracking = true; sx = e.clientX; sy = e.clientY; st = performance.now()
}
function onUp(e: PointerEvent): void {
  if (!tracking) return
  tracking = false
  const dx = e.clientX - sx, dy = e.clientY - sy, dt = Math.max(1, performance.now() - st)
  if (Math.abs(dx) < Math.abs(dy) * 1.4 || Math.abs(dx) < 24) return
  if (Math.abs(dx) > 64 || Math.abs(dx) / dt > 0.11) go(cur.value + (dx < 0 ? 1 : -1))
}

/* ---------- πληκτρολόγιο (expanded): ← → φαγητό, 1·2·3 μερίδα ---------- */
function onKey(e: KeyboardEvent): void {
  if (!isExpanded.value || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return
  const t = e.target as HTMLElement | null
  if (t && (t.closest('input, textarea, [role="dialog"]') || t.isContentEditable)) return
  if (e.key === 'ArrowRight') { e.preventDefault(); go(cur.value + 1, { keyboard: true }) }
  else if (e.key === 'ArrowLeft') { e.preventDefault(); go(cur.value - 1, { keyboard: true }) }
  else if (['1', '2', '3'].includes(e.key) && current.value && !current.value.removed && current.value.food_id !== null) {
    setPortion(current.value, PORTIONS[Number(e.key) - 1].value)
  }
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => { window.removeEventListener('keydown', onKey); window.clearTimeout(advanceTimer) })

// Η μετάβαση τελειώνει → ξαναενεργοποίησε την κίνηση για την επόμενη αλλαγή
watch(cur, async () => { await nextTick(); window.setTimeout(() => { instant.value = false }, 0) })
</script>

<template>
  <div class="screen confirm">
    <TopBar :title="isExpanded ? 'Βρήκα αυτά. Είναι σωστά;' : ''" back :avatar="false" back-to="/log">
      <template v-if="!isExpanded" #row><SlotPicker v-model="log.slot" on-cover /></template>
      <template v-if="!isExpanded">
        <h2 class="headline">{{ log.active.length ? 'Βρήκα αυτά. Είναι σωστά;' : 'Η λίστα άδειασε' }}</h2>
        <ul class="strip" aria-label="Φαγητά αυτού του γεύματος">
          <li v-for="(it, i) in log.items" v-show="!it.removed || i === cur" :key="it.key">
            <button type="button" class="mini pressable" :class="{ 'mini--cur': i === cur, 'mini--off': it.removed }"
                    :aria-current="i === cur ? 'true' : undefined" :aria-label="`${it.name_el}: ${status(it)}`" @click="go(i)">
              <Icon v-if="it.food_id === null && !it.removed" name="search" :size="22" :stroke="2.4" />
              <FoodSticker v-else :name="it.name_el" :group="it.food_group" :size="42" :tilt="i % 2 ? 4 : -4" :empty="it.removed" />
              <span v-if="!it.removed && it.food_id !== null && it.portion !== null" class="ok"><Icon name="check" :size="13" :stroke="3.2" /></span>
              <span v-else-if="needs(it)" class="need" />
              <span v-if="showYou(it)" class="you">εσύ</span>
            </button>
          </li>
          <li v-if="!log.isFull">
            <button type="button" class="mini mini--add pressable" aria-label="Πρόσθεσε κάτι που λείπει" @click="searchFor()"><Icon name="plus" :size="24" :stroke="2.4" /></button>
          </li>
        </ul>
      </template>
    </TopBar>

    <main class="screen__body page">
      <!-- κενή λίστα: R6, ψάξε ή γράψε -->
      <section v-if="!log.active.length" class="emptylist">
        <span class="hole" aria-hidden="true"><Icon name="plus" :size="40" :stroke="2" /></span>
        <p class="t-body">Αφαίρεσες όλα τα φαγητά. Πρόσθεσε αυτό που έφαγες ή γύρνα πίσω χωρίς να αποθηκεύσεις.</p>
        <div class="two">
          <button type="button" class="out pressable" @click="searchFor()"><Icon name="search" :size="20" />Ψάξε φαγητό</button>
          <button type="button" class="out pressable" @click="router.push({ name: 'text' })"><Icon name="pencil" :size="20" />Γράψε τι έφαγες</button>
        </div>
        <button v-if="lastRemoved" type="button" class="link" @click="log.restore(lastRemoved.key)">Αναίρεση: {{ lastRemoved.name_el }}</button>
      </section>

      <template v-else>
        <div ref="stage" class="stage" @pointerdown="onDown" @pointerup="onUp" @pointercancel="tracking = false">
          <Transition :name="instant ? '' : dir > 0 ? 'next' : 'prev'" mode="out-in" @after-enter="afterEnter">
            <article v-if="current" :key="current.key" class="focus" :aria-label="`${cur + 1} από ${log.items.length}: ${current.name_el}`">
              <!-- η θέση του αυτοκόλλητου -->
              <div class="slot" :class="{ 'slot--q': current.food_id === null && !current.removed, 'slot--off': current.removed }">
                <span class="pager">{{ cur + 1 }} από {{ log.items.length }}</span>
                <button v-if="!current.removed" type="button" class="rm pressable" :aria-label="`Αφαίρεσε: ${current.name_el}`" @click="removeCurrent">
                  <Icon name="x" :size="16" :stroke="2.6" />{{ current.food_id === null ? 'Αφαίρεσε' : 'Δεν το έφαγα' }}
                </button>
                <span v-if="current.food_id === null && !current.removed" class="said">«{{ current.name_el }}»</span>
                <FoodSticker v-else :name="current.name_el" :group="current.food_group" :size="isExpanded ? 168 : 136" :empty="current.removed" />
              </div>

              <div class="details">
                <!-- αφαιρεμένο -->
                <template v-if="current.removed">
                  <h3 class="name name--off" tabindex="-1" data-focus-target>{{ current.name_el }}</h3>
                  <p class="t-body muted">Αφαιρέθηκε από αυτό το γεύμα.</p>
                  <button type="button" class="out pressable" :disabled="log.isFull" @click="log.restore(current.key)"><Icon name="refresh" :size="20" />Αναίρεση</button>
                </template>

                <!-- χωρίς αντιστοίχιση (S08β) -->
                <template v-else-if="current.food_id === null">
                  <p class="q" tabindex="-1" data-focus-target>{{ current.alternatives.length ? 'Δεν το βρήκα. Μήπως είναι ένα από αυτά;' : 'Δεν το βρήκα. Ψάξ’ το για να το προσθέσεις.' }}</p>
                  <div class="cands">
                    <button v-for="a in current.alternatives" :key="a.food_id" type="button" class="cand pressable" @click="log.chooseAlternative(current.key, a)">{{ a.name_el }}</button>
                    <button type="button" class="cand cand--search pressable" @click="searchFor(current)"><Icon name="search" :size="18" />Ψάξ’ το</button>
                  </div>
                </template>

                <!-- βρέθηκε -->
                <template v-else>
                  <h3 class="name" tabindex="-1" data-focus-target>{{ current.name_el }}</h3>
                  <p class="meta">
                    <span v-if="current.ai_suggested" class="ai"><Icon name="sparkle" :size="12" :stroke="2.6" />πρόταση AI</span>
                    <span v-else class="you-chip">πρόσθεσες εσύ</span>
                    <span v-if="current.ai_suggested">{{ log.source === 'text' ? 'από το κείμενό σου' : current.confidence_word }}</span>
                  </p>
                  <p :id="`q-${current.key}`" class="q">Πόσο μεγάλη ήταν η μερίδα;</p>
                  <PortionSelector :model-value="current.portion" :label="`Μερίδα για ${current.name_el}`" @update:model-value="setPortion(current, $event)" />
                  <p v-if="isExpanded" class="keys" aria-hidden="true"><kbd>1</kbd><kbd>2</kbd><kbd>3</kbd> μερίδα · <kbd>←</kbd><kbd>→</kbd> φαγητό</p>
                </template>
              </div>
            </article>
          </Transition>
        </div>
      </template>

      <!-- expanded: πάνελ «Σε αυτό το γεύμα» -->
      <aside v-if="isExpanded" class="side" aria-label="Αποθήκευση γεύματος">
        <div class="field">
          <span class="field__label">Γεύμα</span>
          <SlotPicker v-model="log.slot" />
        </div>
        <h2 class="side-h">Σε αυτό το γεύμα</h2>
        <ul class="rows">
          <li v-for="(it, i) in log.items" :key="it.key">
            <button type="button" class="r pressable" :class="{ 'r--cur': i === cur, 'r--off': it.removed }" :aria-current="i === cur ? 'true' : undefined" @click="go(i)">
              <span v-if="it.food_id === null && !it.removed" class="r-q"><Icon name="search" :size="18" :stroke="2.4" /></span>
              <FoodSticker v-else :name="it.name_el" :group="it.food_group" :size="38" :tilt="i % 2 ? 4 : -4" :empty="it.removed" />
              <span class="r-t"><b>{{ it.name_el }}</b><small>{{ status(it) }}</small></span>
              <Icon v-if="!it.removed && it.food_id !== null && it.portion !== null" name="check" :size="18" :stroke="3" class="r-ok" />
              <span v-else-if="needs(it)" class="r-need" aria-hidden="true" />
            </button>
          </li>
        </ul>
        <button v-if="!log.isFull" type="button" class="add pressable" @click="searchFor()"><Icon name="plus" :size="20" />Πρόσθεσε κάτι που λείπει</button>
        <button type="button" class="cta pressable" :class="{ 'cta--wait': !log.canSave }" :aria-busy="saving || undefined" @click="onCta">
          <span v-if="saving" class="spin" aria-hidden="true" />
          <template v-else-if="log.canSave"><Icon name="check" :size="22" :stroke="3" />Σωστό, αποθήκευσε</template>
          <template v-else><span class="dot" aria-hidden="true" />{{ hint }}</template>
        </button>
        <button type="button" class="link" @click="cancel">Ακύρωση</button>
      </aside>
    </main>

    <footer v-if="!isExpanded" class="screen__footer foot">
      <button v-if="log.active.length" type="button" class="cta pressable" :class="{ 'cta--wait': !log.canSave }" :aria-busy="saving || undefined" @click="onCta">
        <span v-if="saving" class="spin" aria-hidden="true" />
        <template v-else-if="log.canSave"><Icon name="check" :size="22" :stroke="3" />Σωστό, αποθήκευσε</template>
        <template v-else><span class="dot" aria-hidden="true" />{{ hint }}</template>
      </button>
      <button type="button" class="link" @click="cancel">Ακύρωση</button>
    </footer>
    <p class="visually-hidden" aria-live="polite">{{ hint || (log.active.length ? '[*Όλα έτοιμα. Πάτα «Σωστό, αποθήκευσε».]' : '') }}</p>
  </div>
</template>

<style scoped>
/* ---------- εξώφυλλο ---------- */
.headline { font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(34px * var(--text-scale)); line-height: 0.95; text-wrap: balance; margin-top: 2px; }
.strip { display: flex; gap: 10px; align-items: center; padding: 4px 2px 6px; margin: 0 -12px 0 -2px; overflow-x: auto; scrollbar-width: none; }
.strip::-webkit-scrollbar { display: none; }
.mini {
  position: relative; width: 58px; height: 58px; border-radius: 14px; border: 0; padding: 0; background: var(--color-navy-2); color: #fff;
  display: grid; place-items: center; flex: none; transition: background-color var(--motion) ease, box-shadow var(--motion) ease;
}
.mini--cur { background: #fff; color: var(--color-on-primary); box-shadow: 0 0 0 3px var(--color-primary); }
.mini--off { background: transparent; border: 2px dashed rgba(255, 255, 255, 0.45); }
.mini--add { background: transparent; border: 2px dashed rgba(255, 255, 255, 0.55); }
.ok { position: absolute; right: -5px; bottom: -5px; width: 22px; height: 22px; border-radius: 99px; background: #fff; color: var(--color-on-primary); display: grid; place-items: center; box-shadow: 0 0 0 2px var(--color-navy); }
.need { position: absolute; right: -4px; top: -4px; width: 14px; height: 14px; border-radius: 99px; background: var(--color-primary); box-shadow: 0 0 0 2px var(--color-navy); }
.you { position: absolute; left: 50%; bottom: -8px; transform: translateX(-50%); background: #fff; color: var(--color-on-primary); font-weight: 800; font-size: 10px; line-height: 1; padding: 3px 5px; border-radius: 99px; white-space: nowrap; }

/* ---------- σελίδα ---------- */
.page { gap: 12px; padding: 16px 16px 12px; }
.stage { touch-action: pan-y; }
.focus { display: flex; flex-direction: column; gap: 12px; }
.slot { position: relative; height: 178px; border-radius: 22px; background: var(--color-surface); box-shadow: var(--shadow-recess); display: grid; place-items: center; }
.slot--q { height: 132px; background: var(--color-bg); box-shadow: inset 0 0 0 2.5px var(--color-line); }
.slot--off { background: var(--color-bg-alt); box-shadow: none; }
.pager { position: absolute; top: 12px; left: 14px; font-weight: 700; font-size: calc(13px * var(--text-scale)); color: var(--color-text-muted); font-variant-numeric: tabular-nums; }
.rm { position: absolute; top: 6px; right: 6px; height: 40px; display: inline-flex; align-items: center; gap: 4px; padding: 0 12px; border-radius: 999px; border: 0; background: var(--color-bg); color: var(--color-text); font-weight: 700; font-size: calc(13.5px * var(--text-scale)); box-shadow: 0 2px 6px -2px rgba(13, 18, 32, 0.28); }
.said { font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(30px * var(--text-scale)); line-height: 1; color: var(--color-text-muted); padding: 22px 24px 0; text-align: center; text-wrap: balance; }
.details { display: flex; flex-direction: column; gap: 12px; }
[data-focus-target]:focus { outline: none; }
[data-focus-target]:focus-visible { outline: 3px solid var(--color-primary); outline-offset: 4px; border-radius: 6px; }
.name { font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(40px * var(--text-scale)); line-height: 0.92; text-wrap: balance; overflow-wrap: anywhere; }
.name--off { color: var(--color-text-muted); text-decoration: line-through; text-decoration-thickness: 3px; }
.meta { display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: calc(13.5px * var(--text-scale)); color: var(--color-text-muted); }
.ai, .you-chip { display: inline-flex; align-items: center; gap: 4px; height: 24px; padding: 0 9px; border-radius: 999px; color: #fff; font-weight: 800; font-size: calc(12px * var(--text-scale)); }
.ai { background: var(--color-secondary); }
.you-chip { background: var(--color-ink); color: var(--color-on-ink); }
.q { font-weight: 800; font-size: calc(16px * var(--text-scale)); line-height: 1.25; }
.cands { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.cand { min-height: 64px; border-radius: 14px; border: 2px solid var(--color-line); background: var(--color-bg); color: var(--color-text); padding: 6px 8px; font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(21px * var(--text-scale)); line-height: 1; display: flex; align-items: center; justify-content: center; gap: 6px; text-align: center; overflow-wrap: anywhere; }
.cand--search { border-style: dashed; font-family: var(--font-body); font-style: normal; text-transform: none; font-weight: 800; font-size: calc(15px * var(--text-scale)); }
@media (hover: hover) { .cand:hover { background: var(--color-bg-alt); filter: none; } }
.out { height: 54px; width: 100%; border-radius: 16px; border: 2px solid var(--color-ink); background: var(--color-bg); color: var(--color-text); font-weight: 800; font-size: calc(16px * var(--text-scale)); display: flex; align-items: center; justify-content: center; gap: 8px; }
.out:disabled { border-color: var(--color-line); color: var(--color-text-muted); }
.link { min-height: 44px; border: 0; background: transparent; color: var(--color-text); font-weight: 700; font-size: calc(15px * var(--text-scale)); text-decoration: underline; text-underline-offset: 4px; text-decoration-thickness: 1.5px; }

/* κενή λίστα */
.emptylist { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; gap: 14px; }
.hole { width: 150px; height: 186px; border-radius: 20px; border: 3px dashed var(--color-line); display: grid; place-items: center; color: var(--color-absent); transform: rotate(-4deg); }
.emptylist .t-body { max-width: 34ch; font-weight: 600; text-wrap: pretty; }
.two { display: flex; flex-direction: column; gap: 10px; width: 100%; max-width: 420px; }

/* ---------- κάτω μέρος ---------- */
.foot { gap: 2px; border-top: 1px solid var(--color-surface); padding-top: 10px; }
.cta {
  min-height: 58px; width: 100%; border-radius: 16px; border: 0; background: var(--color-primary); color: var(--color-on-primary); padding: 8px 16px;
  font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(23px * var(--text-scale)); line-height: 1;
  display: flex; align-items: center; justify-content: center; gap: 8px; letter-spacing: 0.01em;
}
.cta--wait { background: var(--color-surface); color: var(--color-text); font-family: var(--font-body); font-style: normal; text-transform: none; font-weight: 800; font-size: calc(15.5px * var(--text-scale)); line-height: 1.25; text-align: left; letter-spacing: 0; }
.dot { width: 10px; height: 10px; border-radius: 99px; background: var(--color-primary); flex: none; }
.spin { width: 20px; height: 20px; border-radius: 999px; border: 2.5px solid currentColor; border-right-color: transparent; animation: spin 0.6s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

/* ---------- κίνηση: το επόμενο αυτοκόλλητο μπαίνει από το πλάι (240ms ease-out)· η έξοδος πιο γρήγορη ---------- */
.next-enter-active, .prev-enter-active { transition: transform var(--motion-slide) var(--ease-out), opacity var(--motion-slide) var(--ease-out); }
.next-leave-active, .prev-leave-active { transition: transform calc(var(--motion-slide) * 0.5) ease-in, opacity calc(var(--motion-slide) * 0.5) ease-in; }
.next-enter-from { transform: translateX(36px); opacity: 0; }
.next-leave-to { transform: translateX(-24px); opacity: 0; }
.prev-enter-from { transform: translateX(-36px); opacity: 0; }
.prev-leave-to { transform: translateX(24px); opacity: 0; }

/* ---------- expanded: θέση | λεπτομέρειες (8) · πάνελ (4) ---------- */
@media (min-width: 1024px) {
  .page { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 24px; align-items: start; padding-top: 28px; padding-bottom: 40px; }
  .stage, .emptylist { grid-column: 1 / span 8; min-width: 0; }
  .emptylist { min-height: 520px; }
  .focus { display: grid; grid-template-columns: minmax(240px, 5fr) 7fr; gap: 28px; align-items: start; }
  .slot { height: 300px; }
  .slot--q { height: 220px; }
  .name { font-size: calc(52px * var(--text-scale)); }
  .details { gap: 14px; padding-top: 6px; }
  .keys { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; font-size: calc(13px * var(--text-scale)); font-weight: 600; color: var(--color-text-muted); }
  kbd { min-width: 24px; height: 24px; display: inline-grid; place-items: center; padding: 0 6px; border-radius: 6px; background: var(--color-surface); color: var(--color-text); font: 700 12px/1 var(--font-body); box-shadow: inset 0 -2px 0 var(--color-line); }
  .side { grid-column: 9 / span 4; position: sticky; top: 16px; display: flex; flex-direction: column; gap: 12px; border-radius: 20px; padding: 18px 16px; background: var(--color-bg); box-shadow: 0 0 0 1.5px var(--color-line), 0 18px 30px -24px rgba(13, 18, 32, 0.5); }
  .side-h { font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(24px * var(--text-scale)); line-height: 1; padding-top: 6px; border-top: 1px solid var(--color-surface); margin-top: 2px; padding-top: 14px; }
  .rows { display: flex; flex-direction: column; gap: 4px; }
  .r { width: 100%; min-height: 56px; display: flex; align-items: center; gap: 12px; padding: 6px 10px 6px 8px; border: 0; border-radius: 14px; background: transparent; color: var(--color-text); text-align: left; }
  .r--cur { background: var(--color-navy); color: #fff; }
  .r--off b { text-decoration: line-through; color: var(--color-text-muted); }
  @media (hover: hover) { .r:not(.r--cur):hover { background: var(--color-bg-alt); filter: none; } }
  .r-q { width: 38px; height: 38px; border-radius: 12px; border: 2px dashed var(--color-line); display: grid; place-items: center; flex: none; }
  .r-t { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
  .r-t b { font-weight: 800; font-size: calc(15px * var(--text-scale)); line-height: 1.2; overflow-wrap: anywhere; }
  .r-t small { font-weight: 600; font-size: calc(12.5px * var(--text-scale)); color: var(--color-text-muted); }
  .r--cur .r-t small { color: var(--color-on-navy-muted); }
  .r-ok { color: var(--color-positive); flex: none; }
  .r--cur .r-ok { color: #fff; }
  .r-need { width: 12px; height: 12px; border-radius: 99px; background: var(--color-primary); flex: none; }
  .add { height: 48px; border-radius: 14px; border: 2px dashed var(--color-line); background: transparent; color: inherit; font-weight: 700; font-size: calc(15px * var(--text-scale)); display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
}
</style>
