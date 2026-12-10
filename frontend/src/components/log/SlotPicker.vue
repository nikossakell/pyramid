<script setup lang="ts">
// Chip «Μεσημεριανό ▾» (S08, S09): ανοίγει sheet με τα chips θέσεων. onCover: λευκό περίγραμμα πάνω στο ναυτικό εξώφυλλο.
import { ref } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import Icon from '@/components/ui/Icon.vue'
import SlotChips from './SlotChips.vue'
import { slotLabel, type MealSlot } from '@/api/meals'

withDefaults(defineProps<{ modelValue: MealSlot; onCover?: boolean }>(), { onCover: false })
const emit = defineEmits<{ 'update:modelValue': [v: MealSlot] }>()
const open = ref(false)
function pick(v: MealSlot): void { emit('update:modelValue', v); open.value = false }
</script>

<template>
  <button type="button" class="chip chip--outline slotbtn pressable" :class="{ 'slotbtn--cover': onCover }" aria-haspopup="dialog"
          :aria-label="`Γεύμα: ${slotLabel(modelValue)}. Άλλαξέ το`" @click="open = true">
    {{ slotLabel(modelValue) }}<Icon name="chevron" :size="16" :stroke="2.4" class="down" />
  </button>
  <BottomSheet :open="open" title="Ποιο γεύμα;" @close="open = false">
    <SlotChips :model-value="modelValue" @update:model-value="pick" />
  </BottomSheet>
</template>

<style scoped>
.slotbtn { align-self: flex-start; border-color: var(--color-ink); font-weight: 700; padding: 0 12px 0 16px; }
.slotbtn--cover { align-self: center; background: transparent; color: #fff; border-color: rgba(255, 255, 255, 0.6); font-size: calc(15px * var(--text-scale)); }
@media (hover: hover) { .slotbtn--cover:hover { background: var(--color-navy-2); filter: none; } }
.down { transform: rotate(90deg); }
</style>
