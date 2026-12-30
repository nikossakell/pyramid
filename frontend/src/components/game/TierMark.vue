<script setup lang="ts">
// Βαθμίδα κάρτας (cards.json set): 1–3 ρόμβοι στο χρώμα της. Δείχνει μόνο πόσο δύσκολα βγαίνει η κάρτα από τα πακέτα, ποτέ
// αν ένα φαγητό είναι καλύτερο. Οι αρχικές κάρτες (0) δεν έχουν σήμα. Το πλήθος των ρόμβων λέει ό,τι και το χρώμα.
defineProps<{ tier: 0 | 1 | 2 | 3; label?: string }>()
</script>

<template>
  <span v-if="tier" class="mark" :class="`mark--${tier}`">
    <svg v-for="k in tier" :key="k" class="gem" viewBox="0 0 10 10" aria-hidden="true"><path d="M5 .6 9.4 5 5 9.4 .6 5Z" fill="currentColor" /></svg>
    <span v-if="label" class="lb">{{ label }}</span>
  </span>
</template>

<style scoped>
.mark { display: inline-flex; align-items: center; justify-content: center; gap: 2px; padding: 3px 6px; border-radius: 999px; color: #fff; background: var(--tier-ink); line-height: 1; }
.mark--1 { --tier-ink: #1d7a50; }
.mark--2 { --tier-ink: #1f5fc4; }
.mark--3 { --tier-ink: #5b35b8; }
.gem { width: 8px; height: 8px; display: block; }
.lb { margin-left: 4px; font-weight: 700; font-size: calc(14px * var(--text-scale)); }
</style>
