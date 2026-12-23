<script setup lang="ts">
// Εικονίδια γραμμής 24×24 (stroke currentColor), όπως στα mockups. Μόνο αυτά που χρειάζονται οι οθόνες.
import { ICON_PATHS as PATHS } from './iconPaths'
withDefaults(defineProps<{ name: string; size?: number; stroke?: number }>(), { size: 20, stroke: 2 })
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor" :stroke-width="stroke"
       stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path :d="PATHS[name] ?? PATHS.dot" />
  </svg>
</template>
