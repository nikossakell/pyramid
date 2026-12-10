// Γεύματα και ημέρες. Καμία απάντηση δεν έχει γραμμάρια ή θρεπτικά (R1). Η φωτογραφία πάει ως raw image/jpeg (Blob στη
// μνήμη, ποτέ σε storage). Τίποτα δεν αποθηκεύεται στον server χωρίς /meals/confirm (R5).
import type { StageDiagnostics } from './diagnostics'
import { api, request } from './client'

export type MealSlot = 'breakfast' | 'morning_snack' | 'lunch' | 'afternoon_snack' | 'dinner' | 'snack'
export type MealSource = 'camera' | 'text' | 'manual'
export type Portion = 'small' | 'medium' | 'large'

export type MealItem = { item_id: string; food_id: string; name_el: string; portion: Portion; food_group: string | null; ai_suggested: boolean }
export type Meal = { meal_id: string; eaten_on: string; meal_slot: MealSlot; source: MealSource; created_at: string; items: MealItem[] }
export type Day = { day: string; completed: boolean }

export type Alternative = { food_id: string; name_el: string }
export type Suggestion = {
  food_id: string | null                 // null: δεν βρέθηκε στον πίνακα → το παιδί διαλέγει από alternatives ή ψάχνει
  name_el: string
  confidence_word: 'σίγουρο' | 'ίσως'    // ποτέ αριθμός (R1)
  alternatives: Alternative[]            // 0–3
  portion: Portion | null                // null σήμερα (χωρίς μοντέλο μερίδας)· αν έρθει τιμή, είναι η αρχική επιλογή στο S08
  components: null
}
export type Suggestions = { analysis_id: string; suggestions: Suggestion[]; recognized?: boolean; needs_confirmation: true; diagnostics?: StageDiagnostics | null }

export type ConfirmItem = { food_id: string; portion: Portion; ai_suggested: boolean }
export type ConfirmBody = { client_meal_id: string; eaten_on: string; meal_slot: MealSlot; source: MealSource; items: ConfirmItem[]; analysis_id?: string }
export type ConfirmOut = { meal_id: string; eaten_on: string; meal_slot: MealSlot; food_groups: string[]; created: boolean }

export const MAX_ITEMS_PER_MEAL = 10
export const TEXT_MAX_LENGTH = 300

/** Σειρά και ετικέτες των θέσεων γεύματος (C11). */
export const MEAL_SLOTS: { slot: MealSlot; label: string }[] = [
  { slot: 'breakfast', label: 'Πρωινό' },
  { slot: 'morning_snack', label: 'Δεκατιανό' },
  { slot: 'lunch', label: 'Μεσημεριανό' },
  { slot: 'afternoon_snack', label: 'Απογευματινό' },
  { slot: 'dinner', label: 'Βραδινό' },
  { slot: 'snack', label: 'Σνακ' },
]
export const slotLabel = (slot: MealSlot): string => MEAL_SLOTS.find((s) => s.slot === slot)?.label ?? slot

/** Μερίδα ως λέξη (R1: ποτέ γραμμάρια στο παιδί). Επιλέγεται ΜΙΑ φορά, στο S08 πριν την αποθήκευση (Απόφαση 2026-12-10)·
 *  μερίδα αποθηκευμένου γεύματος δεν αλλάζει ποτέ (καμία PATCH/PUT). */
export const PORTIONS: { portion: Portion; label: string }[] = [
  { portion: 'small', label: 'Μικρή' },
  { portion: 'medium', label: 'Μεσαία' },
  { portion: 'large', label: 'Μεγάλη' },
]
export const portionLabel = (p: Portion): string => PORTIONS.find((x) => x.portion === p)?.label ?? p

export const listMeals = (from: string, to: string) => api.get<Meal[]>('/meals', { from, to })
export const listDays = (from: string, to: string) => api.get<Day[]>('/days', { from, to })
export const completeDay = (day: string) => api.post<Day>(`/days/${day}/complete`)

export const analyzePhoto = (blob: Blob, signal?: AbortSignal, timeoutMs = 25_000) =>
  request<Suggestions>('/meals/photo', { method: 'POST', blob, signal, timeoutMs })
export const analyzeText = (text: string, timeoutMs = 25_000) =>
  request<Suggestions>('/meals/text', { method: 'POST', json: { text }, timeoutMs })
export const confirmMeal = (body: ConfirmBody) => api.post<ConfirmOut>('/meals/confirm', body)
/** Διαγραφή (Απόφαση 2026-12-10): μόνο γεύμα με eaten_on == σήμερα (ρολόι του server)· αλλιώς 409 meal_locked. */
export const deleteMeal = (mealId: string) => api.delete<void>(`/meals/${mealId}`)
export const deleteMealItem = (mealId: string, itemId: string) =>
  api.delete<{ meal_deleted: boolean }>(`/meals/${mealId}/items/${itemId}`)
/** Ποιο γεύμα δείχνει κουμπί διαγραφής: μόνο της σημερινής ημέρας. Τα προηγούμενα είναι μόνο για ανάγνωση. */
export const canDeleteMeal = (meal: Pick<Meal, 'eaten_on'>, today: string): boolean => meal.eaten_on === today
/** Ίδιος κανόνας με τον server (meal_service.MIN_FOODS_FOR_COMPLETE_DAY): πλήρης ημέρα με λιγότερα τρόφιμα παύει να
 *  είναι πλήρης. Το PWA το χρησιμοποιεί μόνο για να προειδοποιήσει στο M07· την κατάσταση τη δίνει το GET /days. */
export const MIN_FOODS_FOR_COMPLETE_DAY = 2
/** Πόσα τρόφιμα μένουν στην ημέρα αν διαγραφεί ένα τρόφιμο (itemId) ή, χωρίς itemId, όλο το γεύμα. */
export const foodsLeftAfterDelete = (dayMeals: Meal[], meal: Meal, itemId?: string): number =>
  dayMeals.reduce((n, m) => n + m.items.length, 0) - (itemId ? 1 : meal.items.length)
