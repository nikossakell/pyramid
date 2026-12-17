<script setup lang="ts">
// C30 Πλήρης μέρα (Απόφαση 2026-12-17): ΧΩΡΙΣ κουμπί δήλωσης. Η μέρα γίνεται «πλήρης» μόνη της όταν τελειώσει (ώρα
// Ελλάδας) με τουλάχιστον MIN_MEALS_FOR_COMPLETE_DAY γεύματα (server: COMPLETE_DAY_MODE=auto, AUTO_COMPLETE_MIN_MEALS).
// Στη θέση του κουμπιού μια ετικέτα με εικονίδιο: πόσα γεύματα λείπουν ή ότι η μέρα θα μετρήσει. Χωρίς ενοχή.
import { computed } from 'vue'
import Icon from '@/components/ui/Icon.vue'

const MIN_MEALS_FOR_COMPLETE_DAY = 2

const props = defineProps<{ completed: boolean; meals: number }>()

const missing = computed(() => Math.max(0, MIN_MEALS_FOR_COMPLETE_DAY - props.meals))
const text = computed(() => {
  if (props.completed) return 'Η σημερινή μέρα μετράει ήδη ως πλήρης.'
  if (missing.value === 0) return 'Τέλεια! Η μέρα θα μετρήσει ως πλήρης μόλις τελειώσει.'
  return `Πρόσθεσε ακόμα ${missing.value === 1 ? '1 γεύμα' : `${missing.value} γεύματα`} για να θεωρηθεί η μέρα πλήρης.`
})
</script>

<template>
  <p class="day" :class="{ 'day--ok': completed || missing === 0 }" role="status" data-test="day-progress">
    <span class="ico"><Icon :name="completed || missing === 0 ? 'calendar-check' : missing === 1 ? 'info' : 'warning'" :size="18" :stroke="2.2" /></span>
    <span class="txt">{{ text }}</span>
  </p>
</template>

<style scoped>
.day { display: flex; align-items: center; gap: 10px; padding: 10px 14px; border-radius: 14px; background: var(--color-bg-alt); font-weight: 600; font-size: calc(14.5px * var(--text-scale)); line-height: 1.4; }
.ico { width: 30px; height: 30px; flex: none; border-radius: 999px; display: grid; place-items: center; background: var(--color-primary); color: var(--color-on-primary); }
.day--ok .ico { background: var(--color-positive); color: #fff; }
.txt { min-width: 0; }
</style>
