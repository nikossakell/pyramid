<script setup lang="ts">
// C10 PortionSelector (Άλμπουμ): τρία μεγάλα πλακίδια Μικρή / Μεσαία / Μεγάλη με σωρό, χωρίς γραμμάρια (D3).
// Χωρίς επιλογή = διακεκομμένο πορτοκαλί περίγραμμα («απαιτείται πριν την αποθήκευση»). Πλήκτρα ← → μέσα στην ομάδα.
import { PORTIONS, type Portion } from '@/api/meals'
import PortionHeap from '@/components/album/PortionHeap.vue'
const props = withDefaults(defineProps<{ modelValue: Portion | null; label?: string; compact?: boolean }>(), { compact: false })
const emit = defineEmits<{ 'update:modelValue': [v: Portion] }>()

function onKey(e: KeyboardEvent, i: number): void {
  if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return
  e.preventDefault()
  e.stopPropagation()
  const n = (i + (e.key === 'ArrowRight' ? 1 : PORTIONS.length - 1)) % PORTIONS.length
  emit('update:modelValue', PORTIONS[n].value)
  const group = (e.currentTarget as HTMLElement).parentElement
  ;(group?.children[n] as HTMLElement | undefined)?.focus()
}
const tabIndex = (i: number) => (props.modelValue === null ? (i === 0 ? 0 : -1) : PORTIONS[i].value === props.modelValue ? 0 : -1)
</script>

<template>
  <div class="sel" :class="{ 'sel--need': modelValue === null, 'sel--compact': compact }" role="radiogroup" :aria-label="label ?? 'Μερίδα'">
    <button v-for="(p, i) in PORTIONS" :key="p.value" type="button" role="radio" class="opt pressable"
            :aria-checked="modelValue === p.value" :tabindex="tabIndex(i)"
            @click="emit('update:modelValue', p.value)" @keydown="onKey($event, i)">
      <PortionHeap :portion="p.value" :width="compact ? 40 : 54" />
      <span>{{ p.label }}</span>
    </button>
  </div>
</template>

<style scoped>
.sel { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.opt {
  height: 92px; border-radius: 16px; border: 2px solid var(--color-line); background: var(--color-bg); color: var(--color-text);
  display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 6px; padding: 0 4px 12px;
  font-family: var(--font-display); font-weight: 800; font-style: italic; text-transform: uppercase; font-size: calc(20px * var(--text-scale)); line-height: 1;
}
.opt svg { color: var(--color-absent); transition: color var(--motion) ease; }
.sel--need .opt { border-style: dashed; border-color: var(--color-primary); }
.opt[aria-checked='true'] { background: var(--color-navy); border-color: var(--color-navy); color: #fff; }
.opt[aria-checked='true'] svg { color: var(--color-primary); }
@media (hover: hover) { .opt:hover:not([aria-checked='true']) { background: var(--color-bg-alt); filter: none; } }
.sel--compact .opt { height: 68px; padding-bottom: 9px; font-size: calc(17px * var(--text-scale)); }
</style>
