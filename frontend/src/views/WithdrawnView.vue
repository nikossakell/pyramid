<script setup lang="ts">
// Μετά την ανάκληση συγκατάθεσης (Απόφαση 2026-12-13): τελική οθόνη, χωρίς κουμπί ή σύνδεσμο προς την εφαρμογή. Ο
// λογαριασμός δεν υπάρχει πια στον server και η συσκευή έχει καθαριστεί (stores/auth.withdraw).
import TopBar from '@/components/ui/TopBar.vue'
import LogoMark from '@/components/ui/LogoMark.vue'
import { WITHDRAWN_COPY, WITHDRAWN_TITLE } from '@/lib/copy'
</script>

<template>
  <div class="screen">
    <TopBar :avatar="false" />
    <main class="screen__body body">
      <LogoMark :height="96" />
      <h2 class="t-display headline">{{ WITHDRAWN_TITLE }}</h2>
      <p class="t-body muted">{{ WITHDRAWN_COPY }}</p>
    </main>
  </div>
</template>

<style scoped>
.body { align-items: center; text-align: center; padding: 24px; gap: 22px; }
.headline { font-size: calc(34px * var(--text-scale)); line-height: 1.18; }
@media (min-width: 1024px) {
  .body { flex: 0 0 auto; max-width: 480px; margin-inline: auto; margin-block: auto; padding: 48px 32px 32px; border: 1px solid var(--color-line); border-radius: 24px; box-shadow: var(--shadow-card); }
}
</style>
