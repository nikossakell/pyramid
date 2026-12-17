<script setup lang="ts">
// Αγαπημένο φαγητό (Απόφαση 2026-12-17): το παιδί το διαλέγει από την αναζήτηση του καταλόγου (GET /foods/search), όχι ως
// ελεύθερο κείμενο. Μόλις το διαλέξει, βλέπει αμέσως τι έχει (GET /foods/{id}/about, σε λέξεις, μόνο θετικά). Δεν
// αποθηκεύει: v-model = το φαγητό που διαλέχτηκε (ή null)· την αποθήκευση την κάνει η οθόνη (S03 / S17).
// Πεδίο: ΕΝΑ πλαίσιο, ίδιο με την αναζήτηση της καταγραφής (S10: εικονίδιο μέσα αριστερά, «x» δεξιά)· όχι η καθολική
// .input μέσα σε άλλο πλαίσιο. Combobox (ARIA): ↑ ↓ στα αποτελέσματα, Enter διαλέγει, Esc καθαρίζει.
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'
import Icon from '@/components/ui/Icon.vue'
import { ApiError, OFFLINE } from '@/api/client'
import { getFoodAbout, searchFoods, type Food, type FoodAbout } from '@/api/foods'
import { useMealsStore } from '@/stores/meals'

const MIN_CHARS = 2
const MAX_RESULTS = 8
const model = defineModel<FoodAbout | null>({ default: null })
const meals = useMealsStore()
const uid = useId()
const inputId = `fav-search-${uid}`
const listId = `fav-results-${uid}`
const input = ref<HTMLInputElement | null>(null)
const q = ref('')
const results = ref<Food[]>([])
const active = ref(-1)
const searching = ref(false)
const loadingAbout = ref<string | null>(null)
const offline = ref(false)
let timer: ReturnType<typeof setTimeout> | null = null
let seq = 0

const term = computed(() => q.value.trim())
const open = computed(() => results.value.length > 0)
const status = computed(() => {
  if (!term.value) return ''
  if (term.value.length < MIN_CHARS) return 'Γράψε ακόμα ένα γράμμα…'
  if (offline.value) return 'Χρειάζεται σύνδεση για την αναζήτηση.'
  if (searching.value && !results.value.length) return 'Ψάχνω…'
  if (!searching.value && !results.value.length) return 'Δεν το βρήκα. Δοκίμασε με άλλη λέξη, π.χ. «μακαρόνια».'
  return ''
})
const groupLabel = (code: string) => meals.groups.find((g) => g.code === code)?.label_el ?? ''

async function run(): Promise<void> {
  const t = term.value
  if (t.length < MIN_CHARS) { results.value = []; searching.value = false; return }
  const my = ++seq
  searching.value = true
  offline.value = false
  try {
    const r = await searchFoods(t)
    if (my === seq) { results.value = r.slice(0, MAX_RESULTS); active.value = results.value.length ? 0 : -1 }
  } catch (e) {
    if (my === seq) { results.value = []; offline.value = e instanceof ApiError && e.status === OFFLINE }
  } finally {
    if (my === seq) searching.value = false
  }
}
watch(q, () => {
  if (timer) clearTimeout(timer)
  if (term.value.length >= MIN_CHARS) searching.value = true
  timer = setTimeout(run, 200)
})
onBeforeUnmount(() => { if (timer) clearTimeout(timer) })

function clear(): void {
  q.value = ''
  results.value = []
  active.value = -1
  input.value?.focus()
}

async function pick(f: Food): Promise<void> {
  if (loadingAbout.value) return
  loadingAbout.value = f.food_id
  try {
    model.value = await getFoodAbout(f.food_id)
  } catch {
    model.value = { ...f, about_el: '' }
  } finally {
    loadingAbout.value = null
  }
  q.value = ''
  results.value = []
}

function onKey(e: KeyboardEvent): void {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    if (!open.value) return
    e.preventDefault()
    const n = results.value.length
    active.value = (active.value + (e.key === 'ArrowDown' ? 1 : -1) + n) % n
  } else if (e.key === 'Enter') {
    e.preventDefault()
    const f = results.value[active.value] ?? results.value[0]
    if (f) pick(f)
  } else if (e.key === 'Escape' && q.value) {
    e.preventDefault()
    clear()
  }
}

async function change(): Promise<void> {
  model.value = null
  await Promise.resolve()
  input.value?.focus()
}
</script>

<template>
  <div class="fp">
    <div v-if="model" class="chosen" role="status">
      <span class="heart"><Icon name="heart" :size="20" :stroke="2.2" /></span>
      <span class="txt">
        <b class="name">{{ model.name_el }}</b>
        <span v-if="model.about_el" class="about">{{ model.about_el }}</span>
      </span>
      <button type="button" class="change pressable" @click="change">Άλλαξε</button>
    </div>
    <template v-else>
      <label :for="inputId" class="visually-hidden">Ψάξε το αγαπημένο σου φαγητό</label>
      <div class="box">
        <Icon name="search" :size="22" class="sicon" />
        <input :id="inputId" ref="input" v-model="q" class="sinput" type="text" inputmode="search" placeholder="Γράψε ένα φαγητό, π.χ. παστίτσιο"
               autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search"
               role="combobox" aria-autocomplete="list" :aria-expanded="open" :aria-controls="listId"
               :aria-activedescendant="open && active >= 0 ? `${listId}-${active}` : undefined" @keydown="onKey" />
        <button v-if="q" type="button" class="clearbtn" aria-label="Καθάρισε" @click="clear"><Icon name="x" :size="20" /></button>
      </div>
      <ul v-show="open" :id="listId" class="results" role="listbox" aria-label="Αποτελέσματα">
        <li v-for="(f, i) in results" :id="`${listId}-${i}`" :key="f.food_id" role="option" :aria-selected="i === active"
            class="res" :class="{ 'res--on': i === active }" @mousedown.prevent @click="pick(f)" @mousemove="active = i">
          <span class="gico"><Icon :name="f.food_group" :size="18" :stroke="2" /></span>
          <span class="rtxt"><span class="rname">{{ f.name_el }}</span><span v-if="groupLabel(f.food_group)" class="rgroup">{{ groupLabel(f.food_group) }}</span></span>
          <Icon :name="loadingAbout === f.food_id ? 'clock' : 'chevron'" :size="18" class="rgo" />
        </li>
      </ul>
      <p class="hint t-caption" aria-live="polite">{{ status }}</p>
    </template>
  </div>
</template>

<style scoped>
.fp { display: flex; flex-direction: column; gap: 6px; }
/* ένα πλαίσιο (όπως το S10): το ίδιο το input έχει το περίγραμμα, το εικονίδιο και το «x» είναι μέσα του */
.box { position: relative; }
.sicon { position: absolute; left: 14px; top: 50%; transform: translateY(-50%); color: var(--color-text-muted); pointer-events: none; }
.sinput { width: 100%; height: 52px; border-radius: 16px; border: 2px solid var(--color-absent); padding: 0 48px 0 46px; font-size: calc(17px * var(--text-scale));
  background: var(--color-bg); color: var(--color-text); -webkit-appearance: none; appearance: none; }
.sinput:focus { outline: none; border-color: var(--color-ink); box-shadow: 0 0 0 3px rgba(255, 90, 31, 0.3); }
.sinput::placeholder { color: var(--color-text-muted); }
.clearbtn { position: absolute; right: 4px; top: 4px; width: 44px; height: 44px; border: 0; background: transparent; border-radius: 999px; color: inherit; display: flex; align-items: center; justify-content: center; }
.results { display: flex; flex-direction: column; padding: 4px; border-radius: 16px; background: var(--color-bg); box-shadow: 0 0 0 1.5px var(--color-line), 0 12px 24px -16px rgba(13, 18, 32, 0.45); }
.res { min-height: 52px; display: flex; align-items: center; gap: 10px; padding: 4px 10px; border-radius: 12px; cursor: pointer; }
.res--on { background: var(--color-surface); }
.gico { width: 32px; height: 32px; flex: none; border-radius: 10px; display: grid; place-items: center; background: var(--color-positive); color: #fff; }
.rtxt { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.rname { font-weight: 700; font-size: calc(15px * var(--text-scale)); }
.rgroup { font-size: calc(12.5px * var(--text-scale)); color: var(--color-text-muted); }
.rgo { flex: none; color: var(--color-text-muted); }
.hint { min-height: 1.2em; margin: 0; padding: 0 4px; color: var(--color-text-muted); }
.chosen { display: flex; align-items: flex-start; gap: 12px; padding: 12px; border-radius: 16px; background: var(--color-bg); }
.heart { width: 36px; height: 36px; flex: none; border-radius: 999px; display: grid; place-items: center; background: var(--color-primary); color: var(--color-on-primary); }
.txt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.name { font-weight: 800; font-size: 17px; }
.about { font-size: 14px; line-height: 1.45; color: var(--color-text-muted); }
.change { flex: none; height: 36px; padding: 0 12px; border-radius: 10px; border: 1.5px solid var(--color-line); background: transparent; color: inherit; font-weight: 700; font-size: 13px; }
</style>
