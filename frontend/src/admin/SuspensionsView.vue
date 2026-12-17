<script setup lang="ts">
// A05 Αναστολές φωτογραφίας (μόνο pi): κωδικός, έως πότε, πλήθος απορρίψεων· «Άρση».
import { onMounted, ref } from 'vue'
import { ApiError } from '@/api/client'
import { ALERTS, FORBIDDEN, LOAD_ERROR, SUSPENSIONS, formatTime } from './copy'
import { adminApi, type Suspension } from './api'

const items = ref<Suspension[]>([])
const error = ref<string | null>(null)
const done = ref(false)
const busy = ref<string | null>(null)

async function load(): Promise<void> {
  try { items.value = await adminApi.suspensions(); error.value = null } catch { error.value = LOAD_ERROR }
}
async function lift(pid: string): Promise<void> {
  if (!window.confirm(SUSPENSIONS.confirm)) return
  busy.value = pid
  try {
    await adminApi.lift(pid)
    done.value = true
  } catch (e) {
    error.value = e instanceof ApiError && e.status === 403 ? FORBIDDEN : LOAD_ERROR
  } finally {
    busy.value = null
    await load()
  }
}
onMounted(load)
</script>

<template>
  <section>
    <h1>{{ SUSPENSIONS.title }}</h1>
    <div v-if="error" class="error" role="alert">{{ error }}</div>
    <div v-if="done" class="notice" role="status">{{ SUSPENSIONS.lifted }}</div>
    <table v-if="items.length" class="rtable">
      <thead><tr><th>{{ ALERTS.code }}</th><th>{{ SUSPENSIONS.until }}</th><th>{{ SUSPENSIONS.rejections }}</th><th></th></tr></thead>
      <tbody>
        <tr v-for="s in items" :key="s.participant_id" data-test="suspension">
          <td class="mono" :data-label="ALERTS.code">{{ s.participant_id }}</td>
          <td :data-label="SUSPENSIONS.until">{{ formatTime(s.suspended_until) }}</td>
          <td :data-label="SUSPENSIONS.rejections">{{ s.n_rejections }}</td>
          <td><button type="button" :disabled="busy !== null" @click="lift(s.participant_id)">{{ SUSPENSIONS.lift }}</button></td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="!error" class="muted">{{ SUSPENSIONS.empty }}</p>
  </section>
</template>
