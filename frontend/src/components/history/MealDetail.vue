<script setup lang="ts">
// S12β Λεπτομέρεια γεύματος: τρόφιμα με μερίδα ως λέξη, πρόταση ομάδων, χωρίς γραμμάρια. «Διόρθωσε» είναι ΑΠΟΦΑΣΗ
// και δεν υλοποιείται. M07 DeleteMeal → DELETE /meals/{id}· με ALLOW_MEAL_DELETE=false ο server απαντά 403 → μαύρο toast.
// Κοινό περιεχόμενο για τη σελίδα MealDetailView (compact/medium) και το πάνελ δεξιά του S12 (expanded).
// Άλμπουμ: τα τρόφιμα ως αυτοκόλλητα σε θέσεις (όνομα + σωρός μερίδας), οι ομάδες ως πράσινα chips.
import { computed, ref } from 'vue'
import AppButton from '@/components/ui/AppButton.vue'
import Icon from '@/components/ui/Icon.vue'
import FoodSticker from '@/components/album/FoodSticker.vue'
import PortionHeap from '@/components/album/PortionHeap.vue'
import CenterDialog from '@/components/ui/CenterDialog.vue'
import { ApiError } from '@/api/client'
import { deleteMeal, PORTIONS, slotLabel, type Meal } from '@/api/meals'
import { weekdayName } from '@/lib/dates'
import { useMealsStore } from '@/stores/meals'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ meal: Meal; heading?: boolean }>()
const emit = defineEmits<{ deleted: [] }>()
const meals = useMealsStore()
const ui = useUiStore()

const confirmOpen = ref(false)
const deleting = ref(false)

const SOURCE = { camera: 'με φωτογραφία', text: 'με κείμενο', manual: 'με αναζήτηση' } as const
const portionLabel = (p: string) => PORTIONS.find((x) => x.value === p)?.label ?? p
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

function openDelete(): void { confirmOpen.value = true }
defineExpose({ openDelete })

async function doDelete(): Promise<void> {
  deleting.value = true
  const id = props.meal.meal_id
  try {
    await deleteMeal(id)
    meals.removeMeal(id)
    confirmOpen.value = false
    ui.toast('Το γεύμα διαγράφηκε.', 'success')
    emit('deleted')
  } catch (e) {
    confirmOpen.value = false
    if (e instanceof ApiError && e.status === 403 && e.detail === 'meal_delete_disabled') ui.toast('Η διαγραφή δεν είναι διαθέσιμη τώρα. Αν θες να αλλάξει κάτι, μίλα με την ομάδα.', 'error')
    else if (e instanceof ApiError && e.status === 404) { meals.removeMeal(id); emit('deleted') }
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
      <li v-for="(i, n) in meal.items" :key="i.food_id" class="cell">
        <FoodSticker :name="i.name_el" :group="i.food_group" :size="heading ? 64 : 72" :tilt="n % 2 ? 4 : -5" />
        <b class="name">{{ i.name_el }}</b>
        <span class="portion"><PortionHeap :portion="i.portion" :width="20" />{{ portionLabel(i.portion) }}</span>
      </li>
    </ul>
    <p v-if="sentence" class="t-body sentence">{{ sentence }}</p>
    <div v-if="groupList.length" class="gchips">
      <span v-for="g in groupList" :key="g.code" class="gchip"><Icon :name="g.code" :size="16" :stroke="2.2" />{{ g.label_el }}</span>
    </div>
    <p class="t-caption muted">Οι αλλαγές κρατιούνται για τη μελέτη.</p>
    <slot name="actions">
      <AppButton variant="ghost" icon="trash" @click="confirmOpen = true">Διαγραφή γεύματος</AppButton>
    </slot>

    <CenterDialog :open="confirmOpen" labelled-by="m07-title" described-by="m07-desc">
      <h2 id="m07-title" class="t-title">Να διαγραφεί το {{ slotLabel(meal.meal_slot).toLowerCase() }};</h2>
      <p id="m07-desc" class="t-body">Θα φύγει από το ιστορικό σου.</p>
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
.cell { border-radius: 16px; background: var(--color-surface); padding: 12px 6px 12px; display: flex; flex-direction: column; align-items: center; gap: 6px; text-align: center; min-width: 0; }
.name { font-family: var(--font-display); font-weight: 900; font-style: italic; text-transform: uppercase; font-size: calc(18px * var(--text-scale)); line-height: 1; overflow-wrap: anywhere; margin-top: 4px; }
.portion { display: flex; align-items: center; gap: 4px; font-weight: 700; font-size: calc(12.5px * var(--text-scale)); color: var(--color-text-muted); }
.sentence { font-weight: 600; }
.gchips { display: flex; flex-wrap: wrap; gap: 6px; }
.gchip { height: 34px; display: inline-flex; align-items: center; gap: 6px; padding: 0 12px 0 8px; border-radius: 999px; background: var(--color-positive); color: #fff; font-weight: 700; font-size: calc(13.5px * var(--text-scale)); }
.two { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
</style>
