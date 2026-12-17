<script setup lang="ts">
// Ένδειξη «ολοκληρωμένη μέρα» (εικονίδιο ημερολογίου με ✓) με εξήγηση (toggletip, 2026-12-17): πατώντας την, ένα μικρό
// μπαλονάκι θυμίζει ότι πλήρης μέρα = μέρα που τελείωσε με τουλάχιστον δύο γεύματα. Κλείνει με κλικ έξω, Esc ή ξανά κλικ.
import { onBeforeUnmount, ref, useId, watch } from 'vue'
import Icon from '@/components/ui/Icon.vue'

withDefaults(defineProps<{ size?: number }>(), { size: 20 })
const open = ref(false)
const root = ref<HTMLElement | null>(null)
const tipId = `cdb-${useId()}`
const TEXT = 'Ολοκληρωμένη μέρα: τελείωσε με τουλάχιστον 2 γεύματα.'

function onOutside(e: PointerEvent): void { if (!root.value?.contains(e.target as Node)) open.value = false }
function onKey(e: KeyboardEvent): void { if (e.key === 'Escape') open.value = false }
watch(open, (on) => {
  const fn = on ? document.addEventListener : document.removeEventListener
  fn.call(document, 'pointerdown', onOutside as EventListener)
  fn.call(document, 'keydown', onKey as EventListener)
})
onBeforeUnmount(() => { open.value = false })
</script>

<template>
  <span ref="root" class="cdb">
    <button type="button" class="done" :aria-expanded="open" :aria-describedby="open ? tipId : undefined" aria-label="Ολοκληρωμένη μέρα: τι σημαίνει"
            data-test="complete-day" @click.stop="open = !open">
      <Icon name="calendar-check" :size="size" :stroke="2.2" />
    </button>
    <span v-if="open" :id="tipId" class="tip" role="tooltip"><Icon name="info" :size="14" :stroke="2.4" />{{ TEXT }}</span>
  </span>
</template>

<style scoped>
.cdb { position: relative; display: inline-flex; flex: none; }
/* ίδια όψη με πριν: κύκλος στο χρώμα του κειμένου (αντεστραμμένο) */
.done { width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center; border: 0; padding: 0; border-radius: 999px; background: var(--color-text); color: var(--color-bg); cursor: pointer; }
.done:focus-visible { outline: 3px solid var(--color-primary); outline-offset: 2px; }
.tip { position: absolute; top: calc(100% + 6px); right: 0; z-index: 30; width: max-content; max-width: 220px; display: flex; gap: 6px; align-items: flex-start; padding: 8px 10px; border-radius: 10px; background: var(--color-navy); color: #fff; font-weight: 600; font-size: 13px; line-height: 1.35; box-shadow: 0 10px 24px -12px rgba(13, 18, 32, 0.6); }
.tip :deep(svg) { flex: none; margin-top: 1px; }
</style>
