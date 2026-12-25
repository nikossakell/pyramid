<script setup lang="ts">
// Κουμπί «?» που ανοίγει τις οδηγίες του παιχνιδιού (2026-12-25, στη θέση του κίτρινου κουμπιού Βοήθειας). Ποτέ κίτρινο: το
// --color-help σημαίνει γραμμές υποστήριξης σε όλη την εφαρμογή, και αυτές μένουν στο Προφίλ.
import { manualOpen } from '@/game/manual'
import { GAME } from '@/lib/copy'

withDefaults(defineProps<{ dark?: boolean }>(), { dark: false })
</script>

<template>
  <button type="button" class="mbtn pressable" :class="{ 'mbtn--dark': dark }" data-manual-button :aria-label="GAME.manual.title" aria-haspopup="dialog" @click="manualOpen = true">
    <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M8.6 8.9a3.4 3.4 0 1 1 5.6 2.6c-1.3 1-2.2 1.6-2.2 3.2" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" /><circle cx="12" cy="18.8" r="1.7" fill="currentColor" /></svg>
  </button>
</template>

<style scoped>
.mbtn { width: 44px; height: 44px; flex: none; border-radius: 12px; border: 3px solid currentColor; background: transparent; color: inherit; display: grid; place-items: center; padding: 0; }
.mbtn--dark { background: var(--panel); border: 0; }
.mbtn:focus-visible { outline: 3px solid var(--game-focus, var(--color-text)); outline-offset: 2px; }
</style>
