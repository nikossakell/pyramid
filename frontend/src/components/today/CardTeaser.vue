<script setup lang="ts">
// C17 CardTeaser (ΚΡΑΤΑ): «Ήρθε το πακέτο σου» (→ Κάρτες, όπου ανοίγει μόνο του το M03 του Fridge Fight), «Νέο πακέτο αύριο το
// πρωί» όταν το σημερινό άνοιξε, «Δες τη συλλογή σου» αλλιώς. Χωρίς μήνυμα σφάλματος.
import { RouterLink } from 'vue-router'
import Icon from '@/components/ui/Icon.vue'
import { GAME } from '@/lib/copy'
defineProps<{ unopened: number; cardToday: boolean }>()
</script>

<template>
  <RouterLink v-if="unopened > 0" to="/cards" class="teaser teaser--new pressable">
    <span class="stack" aria-hidden="true"><span class="c c--back" /><span class="c c--front" /></span>
    <span class="txt">
      <span class="t1">{{ GAME.pack.arrived }}</span>
      <span class="t2">{{ GAME.pack.open }}</span>
    </span>
    <Icon name="chevron" :size="20" />
  </RouterLink>
  <RouterLink v-else-if="cardToday" to="/cards" class="teaser teaser--quiet pressable">
    <span class="ico"><Icon name="clock" :size="22" /></span>
    <span class="txt"><span class="t1">Νέο πακέτο αύριο το πρωί</span><span class="t2 muted">Όσο πιο πολλά καταγράφεις, τόσο πιο πιθανό να έχει κάρτα</span></span>
    <Icon name="chevron" :size="20" />
  </RouterLink>
  <RouterLink v-else to="/cards" class="teaser teaser--quiet pressable">
    <span class="t1 grow">Δες τη συλλογή σου</span>
    <Icon name="chevron" :size="20" />
  </RouterLink>
</template>

<style scoped>
.teaser { display: flex; align-items: center; gap: 14px; border-radius: 18px; padding: 12px 16px; text-decoration: none; color: var(--color-text); min-height: 60px; }
.teaser--new { background: var(--color-secondary); color: #fff; }
.teaser--quiet { border: 1.5px solid var(--color-line); }
.stack { position: relative; width: 40px; height: 52px; flex: none; }
.c { position: absolute; width: 32px; height: 46px; border-radius: 7px; }
.c--back { left: 8px; top: 0; border: 2px solid #fff; }
.c--front { left: 0; top: 6px; background: #fff; }
.ico { width: 40px; height: 40px; border-radius: 12px; background: var(--color-surface); display: flex; align-items: center; justify-content: center; flex: none; }
.txt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.t1 { font-weight: 700; font-size: calc(16px * var(--text-scale)); }
.t2 { font-size: calc(14px * var(--text-scale)); }
.grow { flex: 1; font-weight: 600; }
</style>
