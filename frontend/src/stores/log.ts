/**
 * Πρόχειρη καταγραφή (S05 → S06/S09/S10 → S08 → S11). ΜΟΝΟ στη μνήμη: η εικόνα (Blob), το κείμενο του παιδιού και οι
 * προτάσεις δεν γράφονται πουθενά. Τίποτα δεν αποθηκεύεται στον server πριν το «Σωστό, αποθήκευσε» (R5).
 * Το γεύμα που διάλεξε το παιδί (Πρωινό, Μεσημεριανό…) μένει σε όλη την καταγραφή, και αν γυρίσει πίσω στο S05, μέχρι να
 * αποθηκευτεί ή να ακυρωθεί. Μερίδα (μικρή / μεσαία / μεγάλη) διαλέγεται ανά φαγητό στο S08, προεπιλογή 'medium'
 * (DEFAULT_PORTION) ή η μερίδα της πρότασης αν έχει. Μετά την αποθήκευση η μερίδα δεν αλλάζει ποτέ (Απόφαση 2026-12-10):
 * διόρθωση = διαγραφή του φαγητού (μόνο σήμερα) και νέα καταγραφή.
 * «Δεν το έφαγα» βγάζει το φαγητό από τη λίστα (χωρίς αναίρεση· αν το θέλει, το ξαναψάχνει).
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { MAX_ITEMS_PER_MEAL, analyzePhoto, type Alternative, type ConfirmBody, type MealSlot, type MealSource, type Portion, type Suggestion, type Suggestions } from '@/api/meals'
import type { Food } from '@/api/foods'
import { todayIso, appHour, appNow } from '@/lib/dates'
import { uuid } from '@/lib/uuid'

export type DraftItem = {
  key: number
  food_id: string | null                 // null = δεν αντιστοιχίστηκε (S08β)
  name_el: string
  food_group: string | null              // γνωστό από την αναζήτηση· για το S11 εκτός σύνδεσης
  ai_suggested: boolean
  confidence_word: 'σίγουρο' | 'ίσως' | null
  portion: Portion                       // επιλογή του παιδιού στο S08 (προεπιλογή DEFAULT_PORTION)
  alternatives: Alternative[]
}

/** Αρχική μερίδα κάθε φαγητού στο S08, όταν η πρόταση δεν έχει δική της. */
export const DEFAULT_PORTION: Portion = 'medium'
/** Επιλογή γεύματος που δεν αποθηκεύτηκε: κρατιέται για να μην ξαναρωτηθεί, αλλά όχι για πάντα. */
const SLOT_MEMORY_MS = 2 * 60 * 60 * 1000

/** Προεπιλεγμένη θέση γεύματος από την ώρα (S05α): ώρα της εφαρμογής (Ελλάδας), όχι της ζώνης της συσκευής. */
export function slotForNow(now: Date = appNow()): MealSlot {
  const h = appHour(now)
  if (h < 10) return 'breakfast'
  if (h < 12) return 'morning_snack'
  if (h < 16) return 'lunch'
  if (h < 19) return 'afternoon_snack'
  if (h < 23) return 'dinner'
  return 'snack'
}

export const useLogStore = defineStore('log', () => {
  const slot = ref<MealSlot>(slotForNow())
  const slotChosenAt = ref<number | null>(null)       // πότε το διάλεξε το παιδί (null = από την ώρα)
  const eatenOn = ref(todayIso())
  const source = ref<MealSource>('manual')
  const analysisId = ref<string | null>(null)
  const clientMealId = ref(uuid())
  const items = ref<DraftItem[]>([])
  const text = ref('')                               // S09: «Το κείμενό σου κρατήθηκε» (μόνο μνήμη)
  const image = ref<Blob | null>(null)               // S06 → S07, μετά null
  const upload = ref<File | null>(null)              // desktop: αρχείο από S05 → S06 (περνά τα ίδια gates), μετά null
  const photoPassed = ref(false)                     // gate_only: η φωτογραφία ήταν φαγητό → S09 με σχετικό μήνυμα
  let nextKey = 1

  const unresolved = computed(() => items.value.filter((i) => i.food_id === null))
  const canSave = computed(() => items.value.length > 0 && unresolved.value.length === 0)
  const isFull = computed(() => items.value.length >= MAX_ITEMS_PER_MEAL)

  /** Το παιδί διάλεξε γεύμα: μένει σε όλες τις επόμενες οθόνες της καταγραφής. */
  function chooseSlot(s: MealSlot): void {
    slot.value = s
    slotChosenAt.value = Date.now()
  }
  /** Ισχύει ακόμα μια επιλογή γεύματος από πριν (π.χ. γύρισε πίσω χωρίς να προσθέσει φαγητό); */
  function hasChosenSlot(): boolean { return slotChosenAt.value !== null && Date.now() - slotChosenAt.value < SLOT_MEMORY_MS }

  /** Νέα καταγραφή. `keepSlot`: κράτα το γεύμα που διάλεξε το παιδί πριν λίγο (S05 που ξανανοίγει). */
  function start(s?: MealSlot, opts: { keepSlot?: boolean } = {}): void {
    if (s) chooseSlot(s)
    else if (!(opts.keepSlot && hasChosenSlot())) { slot.value = slotForNow(); slotChosenAt.value = null }
    eatenOn.value = todayIso()
    source.value = 'manual'
    analysisId.value = null
    clientMealId.value = uuid()
    items.value = []
    text.value = ''
    image.value = null
    upload.value = null
    photoPassed.value = false
  }

  function setImage(blob: Blob | null): void { image.value = blob }

  /** S07: στέλνει την εικόνα (POST /meals/photo) και την ξεχνά ΠΑΝΤΑ: επιτυχία, σφάλμα ή ακύρωση. null: δεν υπάρχει εικόνα. */
  async function analyzeImage(signal?: AbortSignal): Promise<Suggestions | null> {
    const blob = image.value
    if (!blob) return null
    try {
      return await analyzePhoto(blob, signal)
    } finally {
      image.value = null
    }
  }
  function setUpload(file: File | null): void { upload.value = file }

  /** Προτάσεις από φωτογραφία ή κείμενο → γραμμές του S08. Αντικαθιστά τις προτάσεις AI, κρατά ό,τι πρόσθεσε το παιδί. */
  function applySuggestions(src: 'camera' | 'text', analysis: string, suggestions: Suggestion[]): void {
    source.value = src
    analysisId.value = analysis
    const mine = items.value.filter((i) => !i.ai_suggested)
    const ai = suggestions.map<DraftItem>((s) => ({
      key: nextKey++, food_id: s.food_id, name_el: s.name_el, food_group: null,
      ai_suggested: true, confidence_word: s.confidence_word, alternatives: s.alternatives ?? [],
      portion: s.portion ?? DEFAULT_PORTION,
    }))
    items.value = [...ai, ...mine].slice(0, MAX_ITEMS_PER_MEAL)
  }

  function addFood(food: Food): boolean {
    if (isFull.value) return false
    if (hasFood(food.food_id)) return true
    items.value.push({ key: nextKey++, food_id: food.food_id, name_el: food.name_el, food_group: food.food_group,
      ai_suggested: false, confidence_word: null, alternatives: [], portion: DEFAULT_PORTION })
    return true
  }
  function hasFood(foodId: string): boolean { return items.value.some((i) => i.food_id === foodId) }
  /** Βγάζει το φαγητό από τη λίστα (S10: δεύτερο πάτημα στο ίδιο ✓). */
  function removeFood(foodId: string): void { items.value = items.value.filter((i) => i.food_id !== foodId) }
  /** «Δεν το έφαγα» / «Αφαίρεσε»: φεύγει εντελώς από τη λίστα. */
  function remove(key: number): void { items.value = items.value.filter((i) => i.key !== key) }
  /** S08β: το παιδί διάλεξε εναλλακτική για γραμμή χωρίς αντιστοίχιση. */
  function chooseAlternative(key: number, alt: Alternative): void {
    const it = items.value.find((i) => i.key === key)
    if (it) { it.food_id = alt.food_id; it.name_el = alt.name_el }
  }

  /** S08: μερίδα του φαγητού πριν την αποθήκευση. Δεν υπάρχει αντίστοιχη ενέργεια για αποθηκευμένο γεύμα. */
  function setPortion(key: number, p: Portion): void {
    const it = items.value.find((i) => i.key === key)
    if (it) it.portion = p
  }

  function body(): ConfirmBody {
    const b: ConfirmBody = {
      client_meal_id: clientMealId.value, eaten_on: eatenOn.value, meal_slot: slot.value, source: source.value,
      items: items.value.map((i) => ({ food_id: i.food_id as string, portion: i.portion, ai_suggested: i.ai_suggested })),
    }
    if (analysisId.value) b.analysis_id = analysisId.value
    return b
  }

  return { slot, eatenOn, source, analysisId, clientMealId, items, text, image, upload, photoPassed, unresolved, canSave, isFull,
    chooseSlot, hasChosenSlot, start, setImage, analyzeImage, setUpload, applySuggestions, addFood, hasFood, removeFood, remove, chooseAlternative,
    setPortion, body }
})
