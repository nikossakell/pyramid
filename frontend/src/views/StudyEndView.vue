<script setup lang="ts">
// S19 Τέλος μελέτης (ΚΡΑΤΑ): και όταν ο server απαντά 403 {"study_ended": true} σε οποιοδήποτε αίτημα.
// Ο Ταπ χαιρετά μία φορά (state="bye", docs/mascot.md).
import TopBar from '@/components/ui/TopBar.vue'
import TapMascot from '@/components/mascot/TapMascot.vue'
import Icon from '@/components/ui/Icon.vue'
</script>

<template>
  <div class="screen">
    <TopBar :avatar="false" />
    <main class="screen__body body">
      <TapMascot state="bye" :size="160" />
      <h2 class="t-display headline">Οι 12 εβδομάδες τελείωσαν. Ευχαριστούμε!</h2>
      <div class="card card--surface meet">
        <Icon name="clock" :size="28" />
        <div class="stack">
          <span class="t-heading">Μην ξεχάσεις τη συνάντηση</span>
          <span class="t-body">Θα συμπληρώσεις τα τελευταία ερωτηματολόγια. [*ημερομηνία και τόπος]</span>
        </div>
      </div>
      <p class="muted t-body">[*Τι γίνεται με την πρόσβαση μετά τη μελέτη: απόφαση της ομάδας]</p>
    </main>
  </div>
</template>

<style scoped>
.body { align-items: center; text-align: center; padding: 24px; gap: 22px; }
.headline { font-size: calc(34px * var(--text-scale)); line-height: 1.18; }
.meet { width: 100%; display: flex; gap: 12px; align-items: flex-start; text-align: left; }
/* expanded: κάρτα 480 px στο κέντρο (χωρίς SideNav) */
@media (min-width: 1024px) {
  .body { flex: 0 0 auto; max-width: 480px; margin-inline: auto; margin-block: auto; padding: 48px 32px 32px; border: 1px solid var(--color-line); border-radius: 24px; box-shadow: var(--shadow-card); }
}
</style>
