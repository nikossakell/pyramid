<script setup lang="ts">
// A06 Ανακλήσεις (μόνο pi): κωδικός και ημερομηνία. Τίποτα άλλο δεν έχει μείνει για τον συμμετέχοντα.
import { onMounted, ref } from 'vue'
import { ALERTS, LOAD_ERROR, WITHDRAWALS, formatTime } from './copy'
import { adminApi, type Withdrawal } from './api'

const items = ref<Withdrawal[]>([])
const failed = ref(false)
onMounted(async () => { try { items.value = await adminApi.withdrawals() } catch { failed.value = true } })
</script>

<template>
  <section>
    <h1>{{ WITHDRAWALS.title }}</h1>
    <div v-if="failed" class="error" role="alert">{{ LOAD_ERROR }}</div>
    <table v-if="items.length" class="rtable">
      <thead><tr><th>{{ ALERTS.code }}</th><th>{{ WITHDRAWALS.at }}</th></tr></thead>
      <tbody>
        <tr v-for="w in items" :key="w.participant_id" data-test="withdrawal">
          <td class="mono" :data-label="ALERTS.code">{{ w.participant_id }}</td><td :data-label="WITHDRAWALS.at">{{ formatTime(w.withdrawn_at) }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="!failed" class="muted">{{ WITHDRAWALS.empty }}</p>
  </section>
</template>
