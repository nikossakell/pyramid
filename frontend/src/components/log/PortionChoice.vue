<script setup lang="ts">
// Μερίδα ανά φαγητό στο S08 (Απόφαση 2026-12-10): radiogroup με τρία chips, Μικρή / Μεσαία / Μεγάλη, χωρίς γραμμάρια
// (R1). Διαλέγεται μία φορά πριν την αποθήκευση· αποθηκευμένη μερίδα δεν αλλάζει ποτέ. Στόχοι ≥ 44×44 (--touch),
// βελάκια ← → / ↑ ↓ μέσα στην ομάδα όπως σε κάθε radiogroup.
import { useId } from 'vue'
import { PORTIONS, type Portion } from '@/api/meals'

const props = withDefaults(defineProps<{ modelValue: Portion; label?: string }>(), { label: 'Μερίδα' })
const emit = defineEmits<{ 'update:modelValue': [v: Portion] }>()
const labelId = `portion-${useId()}`

function onKey(e: KeyboardEvent): void {
  const step = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0
  if (!step) return
  e.preventDefault()
  const i = PORTIONS.findIndex((p) => p.portion === props.modelValue)
  const next = PORTIONS[(i + step + PORTIONS.length) % PORTIONS.length]
  emit('update:modelValue', next.portion)
  const group = (e.currentTarget as HTMLElement | null)
  requestAnimationFrame(() => group?.querySelector<HTMLElement>('[aria-checked="true"]')?.focus())
}
</script>

<template>
  <div class="portion">
    <span :id="labelId" class="portion__label">{{ label }}</span>
    <div class="chips" role="radiogroup" :aria-labelledby="labelId" @keydown="onKey">
      <button v-for="p in PORTIONS" :key="p.portion" type="button" role="radio" class="chip"
              :aria-checked="p.portion === modelValue" :tabindex="p.portion === modelValue ? 0 : -1"
              @click="emit('update:modelValue', p.portion)">{{ p.label }}</button>
    </div>
  </div>
</template>

<style scoped>
.portion { display: flex; flex-direction: column; gap: 8px; }
.portion__label { font-weight: 700; font-size: calc(14px * var(--text-scale)); }
.chips { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.chip { justify-content: center; min-width: var(--touch); }
</style>
