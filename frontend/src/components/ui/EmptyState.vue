<script setup lang="ts">
// C26 EmptyState (Άλμπουμ): άδεια θέση του άλμπουμ (διακεκομμένη, στραβά κολλημένη) με εικονίδιο, κείμενο, προαιρετικό κουμπί.
import Icon from './Icon.vue'
defineProps<{ icon?: string; text: string }>()
</script>

<template>
  <div class="empty">
    <span class="ico"><Icon :name="icon ?? 'text'" :size="28" /></span>
    <p class="t-body">{{ text }}</p>
    <slot />
  </div>
</template>

<style scoped>
.empty { background: var(--color-bg-alt); border-radius: 20px; padding: 28px 20px; display: flex; flex-direction: column; align-items: center; gap: 14px; text-align: center; }
.empty .t-body { max-width: 34ch; text-wrap: pretty; }
.ico { width: 64px; height: 78px; border-radius: 16px; border: 3px dashed var(--color-line); color: var(--color-absent); display: flex; align-items: center; justify-content: center; transform: rotate(-4deg); }
</style>
