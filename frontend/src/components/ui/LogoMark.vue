<script setup lang="ts">
// Το σήμα του PYRAMID (public/logo-mark.svg, αναλογία 603 × 802) και προαιρετικά η λέξη «pyramid» δίπλα.
// Το μόνο λογότυπο της εφαρμογής· αντικαθιστά το παλιό placeholder με τα τρίγωνα.
withDefaults(defineProps<{ height?: number; wordmark?: boolean; wordSize?: number }>(), { height: 48, wordmark: false, wordSize: 40 })
</script>

<template>
  <span class="mark" :style="{ gap: wordmark ? '10px' : '0' }">
    <img :class="{ up: wordmark }" src="/logo-mark.svg" alt="" :height="height" :width="Math.round(height * 603 / 802)" />
    <span v-if="wordmark" class="word" :style="{ fontSize: wordSize + 'px' }">pyramid</span>
  </span>
</template>

<style scoped>
.mark { display: inline-flex; align-items: center; }
.mark img { display: block; flex: none; }
/* Δίπλα στη λέξη: η μύτη του σήματος στο ύψος των p και y */
.up { transform: translateY(-5.5%); }
.word { font-family: var(--font-display); font-weight: 400; line-height: 1; letter-spacing: -0.5px; }
</style>
