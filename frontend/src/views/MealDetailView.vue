<script setup lang="ts">
// S12β Λεπτομέρεια γεύματος ως σελίδα (compact/medium· σε expanded το S12 τη δείχνει σε πάνελ δεξιά). Το περιεχόμενο και το
// M07 DeleteMeal είναι στο components/history/MealDetail.vue. Άλμπουμ: ο τίτλος του γεύματος μεγάλος μέσα στο εξώφυλλο·
// η διαγραφή δευτερεύουσα (υπογραμμισμένο κουμπί) και μόνο για σημερινό γεύμα (Απόφαση 2026-12-10).
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import AppButton from '@/components/ui/AppButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import MealDetail from '@/components/history/MealDetail.vue'
import { canDeleteMeal, slotLabel } from '@/api/meals'
import { weekdayName, weekStart } from '@/lib/dates'
import { useMealsStore } from '@/stores/meals'

const route = useRoute()
const router = useRouter()
const meals = useMealsStore()

const id = computed(() => String(route.params.id))
const meal = computed(() => meals.meals.find((m) => m.meal_id === id.value) ?? null)
const looked = ref(false)
const detail = ref<InstanceType<typeof MealDetail> | null>(null)
const SOURCE = { camera: 'με φωτογραφία', text: 'με κείμενο', manual: 'με αναζήτηση' } as const

onMounted(async () => {
  if (!meal.value) { try { await meals.loadRange(weekStart(meals.today), meals.today) } catch { /* offline */ } }
  looked.value = true
})
</script>

<template>
  <div class="screen">
    <TopBar back back-to="/history">
      <template #row><span class="grow" /></template>
      <template v-if="meal">
        <h1 class="t-display big">{{ slotLabel(meal.meal_slot) }}</h1>
        <p class="sub">{{ weekdayName(meal.eaten_on) }} · καταγράφηκε {{ SOURCE[meal.source] }}</p>
      </template>
    </TopBar>
    <main class="screen__body body">
      <MealDetail v-if="meal" ref="detail" :meal="meal" @deleted="router.replace({ name: 'history' })">
        <template #actions><span /></template>
      </MealDetail>
      <EmptyState v-else-if="looked" icon="history" text="Δεν βρήκα αυτό το γεύμα." />
    </main>
    <footer v-if="meal && canDeleteMeal(meal, meals.today)" class="screen__footer">
      <AppButton variant="ghost" icon="trash" @click="detail?.openDelete()">Διαγραφή γεύματος</AppButton>
    </footer>
  </div>
</template>

<style scoped>
.grow { flex: 1; }
.big { font-size: calc(44px * var(--text-scale)); }
.sub { font-weight: 600; font-size: calc(14px * var(--text-scale)); color: var(--color-on-navy-muted); margin-top: -4px; }
.body { gap: 14px; padding: 16px 16px 16px; }
@media (min-width: 1024px) { .body, .screen > footer { max-width: 720px; } }
</style>
