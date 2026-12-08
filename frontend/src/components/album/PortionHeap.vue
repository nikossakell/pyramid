<script setup lang="ts">
// Σωρός μερίδας (μικρός / μεσαίος / μεγάλος) για τα κουμπιά μερίδας. Σχήμα, όχι ποσότητα: χωρίς γραμμάρια (R1).
import type { Portion } from '@/api/meals'
const props = withDefaults(defineProps<{ portion: Portion; width?: number }>(), { width: 54 })
const PATH: Record<Portion, string> = {
  small: 'M9 19c1-4 3.5-6 6-6s5 2 6 6Z',
  medium: 'M6 19c1.5-6 5-9 9-9s7.5 3 9 9Z',
  large: 'M2.5 19c2-8.5 7-12.5 12.5-12.5S25.5 10.5 27.5 19Z',
}
</script>

<template>
  <svg :width="width" :height="Math.round(width * 0.7)" viewBox="0 0 30 21" aria-hidden="true">
    <path :d="PATH[props.portion]" fill="currentColor" />
    <path d="M1 19.5h28" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
  </svg>
</template>
