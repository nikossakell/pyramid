<script setup lang="ts">
// Ενότητα που ανοίγει και κλείνει με ομαλή αλλαγή ύψους (grid 0fr → 1fr, χωρίς μετρήσεις σε JS). Κλειστή: το περιεχόμενο δεν
// παίρνει εστίαση και δεν διαβάζεται (visibility: hidden). Με μειωμένη κίνηση αλλάζει αμέσως (--motion-sheet: 0ms).
import { ref, useId } from 'vue'

const props = withDefaults(defineProps<{ title: string; startOpen?: boolean }>(), { startOpen: false })
const open = ref(props.startOpen)
const id = useId()
</script>

<template>
  <section class="dis" :class="{ 'dis--open': open }">
    <h3 class="h">
      <button :id="`${id}-b`" type="button" class="btn" :aria-expanded="open" :aria-controls="`${id}-p`" @click="open = !open">
        <span>{{ title }}</span><span class="chev" aria-hidden="true" />
      </button>
    </h3>
    <div :id="`${id}-p`" class="wrap" role="region" :aria-labelledby="`${id}-b`"><div class="in"><slot /></div></div>
  </section>
</template>

<style scoped>
.dis { border-radius: 14px; background: var(--color-surface); }
.h { font: inherit; }
.btn { width: 100%; min-height: 52px; display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 0 16px; border: 0; border-radius: 14px; background: transparent; color: inherit;
  text-align: left; font-weight: 800; font-size: calc(17px * var(--text-scale)); transition: background-color var(--motion) ease; -webkit-tap-highlight-color: transparent; }
@media (hover: hover) { .btn:hover { background: var(--color-surface-pressed); } }
.btn:focus-visible { outline: 3px solid var(--color-text); outline-offset: 2px; }
.chev { width: 9px; height: 9px; flex: none; border-right: 3px solid currentColor; border-bottom: 3px solid currentColor; transform: translateY(-2px) rotate(45deg); transition: transform var(--motion-sheet) var(--ease-sheet); }
.dis--open .chev { transform: translateY(2px) rotate(225deg); }
.wrap { display: grid; grid-template-rows: 0fr; visibility: hidden; opacity: 0;
  transition: grid-template-rows var(--motion-sheet) var(--ease-sheet), opacity var(--motion) ease, visibility 0s linear var(--motion-sheet); }
.dis--open .wrap { grid-template-rows: 1fr; visibility: visible; opacity: 1; transition-delay: 0s; }
.in { min-height: 0; overflow: hidden; }
</style>
