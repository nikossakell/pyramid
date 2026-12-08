<script setup lang="ts">
// Αυτοκόλλητο τροφίμου (Άλμπουμ): die-cut με λευκό περίγραμμα και απαλή σκιά. Δείχνει το εικονίδιο της ομάδας όταν
// είναι γνωστή, αλλιώς το αρχικό γράμμα του ονόματος. Χωρίς εικονογραφήσεις ανά τρόφιμο (δεν υπάρχουν εγκεκριμένες).
import { computed } from 'vue'
import Icon from '@/components/ui/Icon.vue'

const GROUP_ICONS = new Set(['vegetables', 'fruit', 'legumes', 'whole_grains', 'dairy', 'fish', 'nuts', 'meat', 'eggs'])
const props = withDefaults(defineProps<{ name: string; group?: string | null; size?: number; tilt?: number; empty?: boolean }>(),
  { group: null, size: 56, tilt: -4, empty: false })

const icon = computed(() => (props.group && GROUP_ICONS.has(props.group) ? props.group : null))
const initial = computed(() => props.name.trim().charAt(0).toLocaleUpperCase('el-GR'))
const edge = computed(() => Math.max(2, Math.round(props.size * 0.06)))
</script>

<template>
  <span class="stk" :class="{ 'stk--empty': empty }" aria-hidden="true"
        :style="{ width: `${size}px`, height: `${size}px`, borderWidth: `${edge}px`, transform: `rotate(${tilt}deg)` }">
    <Icon v-if="icon && !empty" :name="icon" :size="Math.round(size * 0.5)" :stroke="2.2" />
    <span v-else-if="!empty" class="ini" :style="{ fontSize: `${Math.round(size * 0.56)}px` }">{{ initial }}</span>
  </span>
</template>

<style scoped>
/* Η μορφή είναι «κομμένη με το χέρι»: ελαφρώς ασύμμετρες γωνίες, όχι κύκλος. */
.stk {
  flex: none; display: inline-grid; place-items: center; box-sizing: border-box;
  border-radius: 44% 52% 48% 50% / 50% 46% 54% 48%; border-style: solid; border-color: #fff;
  background: var(--color-sticker); color: var(--color-text); box-shadow: var(--shadow-sticker);
}
.stk--empty { background: transparent; border-style: dashed; border-color: var(--color-line); box-shadow: none; }
.ini { font-family: var(--font-display); font-weight: 900; font-style: italic; line-height: 1; transform: translateY(2%); }
</style>
