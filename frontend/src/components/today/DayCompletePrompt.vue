<script setup lang="ts">
// C30 DayCompletePrompt: «Κατέγραψες όλα τα σημερινά;» → POST /days/{day}/complete. Δεν είναι pop-up και δεν κλείνει:
// μένει στη θέση του στο Σήμερα ως κουμπί. Ανενεργό μέχρι να υπάρχουν τουλάχιστον MIN_MEALS γεύματα σήμερα (ίδιο όριο
// με τον server), ώστε η «πλήρης μέρα» να σημαίνει κάτι. Μετά τη δήλωση: «Εντάξει, η μέρα κλείνει.»
// Χωρίς επιβράβευση, χωρίς ενοχή.
import { computed, ref } from 'vue'
import AppButton from '@/components/ui/AppButton.vue'
import Icon from '@/components/ui/Icon.vue'

const MIN_MEALS_FOR_COMPLETE_DAY = 2

const props = defineProps<{ completed: boolean; meals: number }>()
const emit = defineEmits<{ confirm: [] }>()

const busy = ref(false)
const ready = computed(() => props.meals >= MIN_MEALS_FOR_COMPLETE_DAY)
// Η γραμμή κάτω από το κουμπί υπάρχει πάντα (άλλο κείμενο ανά κατάσταση), ώστε η κάρτα να κρατά το ίδιο ύψος.
const hint = computed(() => {
  if (ready.value) return 'Πάτα το όταν δεν έχεις άλλο γεύμα για σήμερα.'
  return MIN_MEALS_FOR_COMPLETE_DAY - props.meals === 1 ? 'Ανοίγει μόλις καταγράψεις ένα ακόμα γεύμα.' : 'Ανοίγει μόλις καταγράψεις δύο γεύματα.'
})

async function yes(): Promise<void> {
  if (!ready.value || busy.value) return
  busy.value = true
  try { emit('confirm') } finally { busy.value = false }
}
</script>

<template>
  <div v-if="completed" class="card day done" role="status">
    <span class="ico"><Icon name="calendar-check" :size="20" :stroke="2.2" /></span>
    <span class="t-body">Εντάξει, η μέρα κλείνει.</span>
  </div>
  <section v-else class="card day ask" aria-labelledby="day-complete-q">
    <h2 id="day-complete-q" class="q">Κατέγραψες όλα τα σημερινά;</h2>
    <AppButton :loading="busy" :disabled="!ready" aria-describedby="day-complete-hint" @click="yes">Ναι, αυτά ήταν</AppButton>
    <p id="day-complete-hint" class="t-caption muted hint">{{ hint }}</p>
  </section>
</template>

<style scoped>
.day { border-radius: 18px; }
.ask { display: flex; flex-direction: column; gap: 12px; }
.q { font-weight: 700; font-size: 16px; }
.hint { margin-top: -4px; }
.done { display: flex; align-items: center; gap: 12px; background: var(--color-surface); border-color: transparent; }
.ico { width: 36px; height: 36px; border-radius: 999px; background: var(--color-positive); color: #fff; display: inline-flex; align-items: center; justify-content: center; flex: none; }
</style>
