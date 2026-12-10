<script setup lang="ts">
// C01 HelpButton (ΚΡΑΤΑ): κίτρινο pill (ΜΟΝΟ η Βοήθεια το χρησιμοποιεί), 44 ύψος. Ζει πάντα στο ναυτικό εξώφυλλο (TopBar),
// χωρίς περίγραμμα. Ανοίγει το M01 HelpSheet. Ίδιο στο σκοτεινό θέμα.
import Icon from './Icon.vue'
import { useUiStore } from '@/stores/ui'
const ui = useUiStore()
</script>

<template>
  <button type="button" class="help pressable" aria-label="Βοήθεια: γραμμές υποστήριξης" @click="ui.helpOpen = true">
    <Icon name="help" :size="20" :stroke="2.2" />
    <span>Βοήθεια</span>
  </button>
</template>

<style scoped>
.help {
  height: 44px; min-width: 44px; padding: 0 15px 0 11px; border-radius: 999px; margin-left: auto;
  background: var(--color-help); color: var(--color-on-primary); border: 0;
  font-weight: 800; font-size: calc(14.5px * var(--text-scale)); display: inline-flex; align-items: center; gap: 6px; flex: none;
}
.help:active { background: var(--color-help-pressed); }
</style>
