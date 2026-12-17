<script setup lang="ts">
// A03 Κατάσταση συστήματος: υπηρεσίες, τελευταία εκτέλεση κάθε εργασίας, outbox email, αυτόματα alerts, εκδόσεις.
import { onMounted, ref } from 'vue'
import { LOAD_ERROR, SYSTEM, formatTime } from './copy'
import { adminApi } from './api'

type Job = { job: string; day: string | null; run_at: string; finished_at: string | null; status: string; count: number | null }
type Status = {
  jobs: Job[]
  alert_email: { enabled: boolean; pending: number; retrying: number; failed: number } | null
  risk: { auto_alerts_enabled: boolean; lexicon_version: string; medium_threshold: number; medium_window_days: number }
  services: Record<string, unknown>
  versions: Record<string, unknown>
  photo_components: Record<string, string>
  foods: { rows: number; loggable: number; excluded: number }
}

const status = ref<Status | null>(null)
const failed = ref(false)

onMounted(async () => {
  try { status.value = (await adminApi.systemStatus()) as unknown as Status } catch { failed.value = true }
})
const flat = (o: Record<string, unknown>) =>
  Object.entries(o).filter(([, v]) => v === null || typeof v !== 'object').map(([k, v]) => [k, v === null ? '—' : String(v)])
</script>

<template>
  <section>
    <h1>{{ SYSTEM.title }}</h1>
    <div v-if="failed" class="error" role="alert">{{ LOAD_ERROR }}</div>
    <template v-if="status">
      <h2>{{ SYSTEM.services }}</h2>
      <div class="panel"><dl><template v-for="[k, v] in flat(status.services)" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template></dl></div>

      <h2>{{ SYSTEM.jobs }}</h2>
      <table v-if="status.jobs.length" class="rtable">
        <thead><tr><th>job</th><th>day</th><th>run_at</th><th>finished_at</th><th>status</th><th>count</th></tr></thead>
        <tbody>
          <tr v-for="j in status.jobs" :key="j.job" data-test="job">
            <td class="mono" data-label="job">{{ j.job }}</td><td data-label="day">{{ j.day ?? '—' }}</td>
            <td data-label="run_at">{{ formatTime(j.run_at) }}</td>
            <td data-label="finished_at">{{ j.finished_at ? formatTime(j.finished_at) : '—' }}</td>
            <td data-label="status"><span class="badge" :class="{ 'badge--high': j.status === 'failed' }">{{ j.status }}</span></td>
            <td data-label="count">{{ j.count ?? '—' }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="muted">{{ SYSTEM.noJobs }}</p>

      <h2>{{ SYSTEM.email }}</h2>
      <div class="panel" data-test="email">
        <p v-if="status.alert_email && !status.alert_email.enabled" class="muted">{{ SYSTEM.emailDisabled }}</p>
        <dl v-if="status.alert_email">
          <dt>{{ SYSTEM.pending }}</dt><dd>{{ status.alert_email.pending }}</dd>
          <dt>{{ SYSTEM.retrying }}</dt><dd>{{ status.alert_email.retrying }}</dd>
          <dt>{{ SYSTEM.failed }}</dt><dd><span class="badge" :class="{ 'badge--high': status.alert_email.failed > 0 }">{{ status.alert_email.failed }}</span></dd>
        </dl>
      </div>

      <h2>{{ SYSTEM.risk }}</h2>
      <div class="panel">
        <dl>
          <dt>{{ SYSTEM.risk }}</dt><dd>{{ status.risk.auto_alerts_enabled ? SYSTEM.riskOn : SYSTEM.riskOff }}</dd>
          <dt>lexicon</dt><dd class="mono">{{ status.risk.lexicon_version }}</dd>
          <dt>medium</dt><dd>{{ status.risk.medium_threshold }} / {{ status.risk.medium_window_days }} d</dd>
        </dl>
      </div>

      <h2>{{ SYSTEM.photo }}</h2>
      <div class="panel"><dl><template v-for="(v, k) in status.photo_components" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template></dl></div>

      <h2>{{ SYSTEM.foods }}</h2>
      <div class="panel"><dl><template v-for="(v, k) in status.foods" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template></dl></div>

      <h2>{{ SYSTEM.versions }}</h2>
      <div class="panel"><dl class="mono"><template v-for="[k, v] in flat(status.versions)" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template></dl></div>
    </template>
  </section>
</template>
