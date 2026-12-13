<script setup lang="ts">
// S12β Λεπτομέρεια γεύματος: τρόφιμα με τη μερίδα ως λέξη (μόνο ανάγνωση), πρόταση ομάδων, χωρίς γραμμάρια. Η μερίδα
// διαλέγεται μία φορά στο S08 και δεν αλλάζει ποτέ (Απόφαση 2026-12-10): καμία ενέργεια «Διόρθωσε».
// Διαγραφή (Απόφαση 2026-12-10): ΜΟΝΟ για γεύμα της σημερινής ημέρας (canDeleteMeal)· κουμπί σε κάθε τρόφιμο
// (DELETE /meals/{id}/items/{item_id}) και για όλο το γεύμα (DELETE /meals/{id}), πάντα με επιβεβαίωση M07. Προηγούμενες
// ημέρες: μόνο ανάγνωση, χωρίς κουμπί. 409 meal_locked (π.χ. πέρασαν τα μεσάνυχτα) → ουδέτερο κείμενο και ανανέωση.
// Η διαγραφή θέλει σύνδεση (καμία ουρά διαγραφών). Αν η σημερινή ημέρα είναι πλήρης και θα μείνει με < 2 τρόφιμα, το M07
// προειδοποιεί ότι παύει να είναι πλήρης (τον κανόνα τον εφαρμόζει ο server).
// Κοινό περιεχόμενο για τη σελίδα MealDetailView (compact/medium) και το πάνελ δεξιά του S12 (expanded).
// Άλμπουμ: τα τρόφιμα ως αυτοκόλλητα σε θέσεις, οι ομάδες ως πράσινα chips.
import { computed, ref } from 'vue'
import AppButton from '@/components/ui/AppButton.vue'
import Icon from '@/components/ui/Icon.vue'
import FoodSticker from '@/components/album/FoodSticker.vue'
import CenterDialog from '@/components/ui/CenterDialog.vue'
import { ApiError } from '@/api/client'
import { canDeleteMeal, foodsLeftAfterDelete, MIN_FOODS_FOR_COMPLETE_DAY, portionLabel, slotLabel, type Meal, type MealItem } from '@/api/meals'
import { DAY_REOPENS_COPY, MEAL_LOCKED_COPY, PAST_MEAL_COPY } from '@/lib/copy'
import { weekdayName } from '@/lib/dates'
import { useMealsStore } from '@/stores/meals'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ meal: Meal; heading?: boolean }>()
const emit = defineEmits<{ deleted: [] }>()
const meals = useMealsStore()
const ui = useUiStore()

const confirmOpen = ref(false)
const deleting = ref(false)
const target = ref<MealItem | null>(null)        // null: όλο το γεύμα
const canDelete = computed(() => canDeleteMeal(props.meal, meals.today))
// Πλήρης ημέρα που θα μείνει με < 2 τρόφιμα: ο server τη γυρίζει σε μη πλήρη· το M07 το λέει πριν τη διαγραφή.
const reopensDay = computed(() => meals.todayCompleted
  && foodsLeftAfterDelete(meals.mealsToday, props.meal, target.value?.item_id) < MIN_FOODS_FOR_COMPLETE_DAY)

const SOURCE = { camera: 'με φωτογραφία', text: 'με κείμενο', manual: 'με αναζήτηση' } as const
const groupList = computed(() => {
  const codes = new Set(props.meal.items.map((i) => i.food_group).filter(Boolean) as string[])
  return meals.shownGroups.filter((g) => codes.has(g.code))
})
const groups = computed(() => groupList.value.map((g) => g.label_el.toLowerCase()))
const sentence = computed(() => {
  const s = slotLabel(props.meal.meal_slot).toLowerCase()
  const l = groups.value
  if (!l.length) return ''
  return l.length === 1 ? `Το ${s} σου είχε ${l[0]}.` : `Το ${s} σου είχε ${l.slice(0, -1).join(', ')} και ${l[l.length - 1]}.`
})

function openDelete(item: MealItem | null = null): void {
  if (!canDelete.value) return
  target.value = item
  confirmOpen.value = true
}
defineExpose({ openDelete, canDelete })

async function doDelete(): Promise<void> {
  deleting.value = true
  const item = target.value
  const last = item !== null && props.meal.items.length === 1
  try {
    const res = await meals.deleteFromMeal(props.meal, item?.item_id)
    confirmOpen.value = false
    if (res === 'locked') { ui.toast(MEAL_LOCKED_COPY, 'info'); return }
    if (res === 'deleted') ui.toast(item && !last ? `Το «${item.name_el}» αφαιρέθηκε.` : 'Το γεύμα διαγράφηκε.', 'success')
    if (item === null || last || res === 'gone') emit('deleted')
  } catch (e) {
    confirmOpen.value = false
    if (e instanceof ApiError && e.status === 0) ui.toast('Η διαγραφή θέλει σύνδεση. Δοκίμασε ξανά όταν συνδεθείς.', 'error')
    else if (!(e instanceof ApiError && (e.status === 401 || e.status === 403))) ui.toast('Δεν έγινε. Δοκίμασε ξανά σε λίγο.', 'error')
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <div class="detail">
    <h2 v-if="heading" class="t-display">{{ slotLabel(meal.meal_slot) }}</h2>
    <p v-if="heading" class="sub">{{ weekdayName(meal.eaten_on) }} · καταγράφηκε {{ SOURCE[meal.source] }}</p>
    <ul class="grid" aria-label="Τρόφιμα">
      <li v-for="(i, n) in meal.items" :key="i.item_id" class="cell">
        <button v-if="canDelete" type="button" class="rm pressable" :aria-label="`Αφαίρεσε: ${i.name_el}`" @click="openDelete(i)">
          <Icon name="trash" :size="18" :stroke="2.2" />
        </button>
        <FoodSticker :name="i.name_el" :group="i.food_group" :size="heading ? 64 : 72" :tilt="n % 2 ? 4 : -5" />
        <b class="name">{{ i.name_el }}</b>
        <span class="portion">{{ portionLabel(i.portion) }} μερίδα</span>
      </li>
    </ul>
    <p v-if="sentence" class="t-body sentence">{{ sentence }}</p>
    <div v-if="groupList.length" class="gchips">
      <span v-for="g in groupList" :key="g.code" class="gchip"><Icon :name="g.code" :size="16" :stroke="2.2" />{{ g.label_el }}</span>
    </div>
    <p v-if="canDelete" class="t-caption muted">Οι αλλαγές κρατιούνται για τη μελέτη.</p>
    <p v-else class="t-caption muted">{{ PAST_MEAL_COPY }}</p>
    <slot v-if="canDelete" name="actions">
      <AppButton variant="ghost" icon="trash" @click="openDelete()">Διαγραφή γεύματος</AppButton>
    </slot>

    <CenterDialog :open="confirmOpen" labelled-by="m07-title" described-by="m07-desc">
      <h2 v-if="target" id="m07-title" class="t-title">Να φύγει το «{{ target.name_el }}»;</h2>
      <h2 v-else id="m07-title" class="t-title">Να διαγραφεί το {{ slotLabel(meal.meal_slot).toLowerCase() }};</h2>
      <p id="m07-desc" class="t-body">{{ target && meal.items.length > 1 ? `Θα φύγει από το ${slotLabel(meal.meal_slot).toLowerCase()} σου.` : 'Θα φύγει από το ιστορικό σου.' }}
        <template v-if="reopensDay"> {{ DAY_REOPENS_COPY }}</template></p>
      <div class="two">
        <AppButton variant="secondary" @click="confirmOpen = false">Άκυρο</AppButton>
        <AppButton variant="destructive" :loading="deleting" @click="doDelete">Διαγραφή</AppButton>
      </div>
    </CenterDialog>
  </div>
</template>

<style scoped>
.detail { display: flex; flex-direction: column; gap: 14px; }
.sub { font-weight: 600; font-size: calc(14px * var(--text-scale)); color: var(--color-text-muted); margin-top: -6px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 10px; }
.cell { position: relative; border-radius: 16px; background: var(--color-surface); padding: 12px 6px 12px; display: flex; flex-direction: column; align-items: center; gap: 6px; text-align: center; min-width: 0; }
.name { font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(18px * var(--text-scale)); line-height: 1; overflow-wrap: anywhere; margin-top: 4px; }
.rm { position: absolute; top: 2px; right: 2px; width: var(--touch); height: var(--touch); display: grid; place-items: center; border: 0; border-radius: 999px; background: transparent; color: var(--color-text-muted); }
.portion { font-weight: 600; font-size: calc(12.5px * var(--text-scale)); color: var(--color-text-muted); }
.sentence { font-weight: 600; }
.gchips { display: flex; flex-wrap: wrap; gap: 6px; }
.gchip { height: 34px; display: inline-flex; align-items: center; gap: 6px; padding: 0 12px 0 8px; border-radius: 999px; background: var(--color-positive); color: #fff; font-weight: 700; font-size: calc(13.5px * var(--text-scale)); }
.two { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
</style>
