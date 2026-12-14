<script setup lang="ts">
// A02 Λεπτομέρεια: χρονολόγιο (μόνο ρόλος, ποτέ label ή σημείωση ανά γεγονός), μία σημείωση για την ειδοποίηση,
// «Ανέλαβα» (in_progress), «Κλείσιμο» (closed), κλιμάκωση για μεσαία που δεν κρατά την ανατροφοδότηση, σύνδεσμος SOP.
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { ApiError } from '@/api/client'
import { ALERTS, DETAIL, EVENT_LABEL, FORBIDDEN, LOAD_ERROR, ROLE_LABEL, SEVERITY_LABEL, SOURCE_LABEL, STATUS_LABEL,
  categoryLabel, formatTime } from './copy'
import { adminApi, type AlertDetail } from './api'

const MAX_NOTE = 500
const route = useRoute()
const id = computed(() => String(route.params.id))
const alert = ref<AlertDetail | null>(null)
const note = ref('')
const error = ref<string | null>(null)
const busy = ref(false)

async function load(): Promise<void> {
  try {
    alert.value = await adminApi.alert(id.value)
    note.value = alert.value.note ?? ''
    error.value = null
  } catch (e) {
    error.value = e instanceof ApiError && e.status === 404 ? DETAIL.notFound : LOAD_ERROR
  }
}

async function act(fn: () => Promise<unknown>): Promise<void> {
  busy.value = true
  try {
    await fn()
    await load()
  } catch (e) {
    error.value = e instanceof ApiError && e.status === 403 ? FORBIDDEN : LOAD_ERROR
  } finally {
    busy.value = false
  }
}

const noteChanged = () => (note.value.trim() || null) !== (alert.value?.note ?? null)
const take = () => act(() => adminApi.setStatus(id.value, 'in_progress', noteChanged() ? note.value.trim() : undefined))
const close = () => act(() => adminApi.setStatus(id.value, 'closed', noteChanged() ? note.value.trim() : undefined))
const escalate = () => act(() => adminApi.escalate(id.value))

onMounted(load)
</script>

<template>
  <section>
    <RouterLink :to="{ name: 'console-alerts' }">{{ DETAIL.back }}</RouterLink>
    <h1>{{ DETAIL.title }}</h1>
    <div v-if="error" class="error" role="alert">{{ error }}</div>
    <template v-if="alert">
      <div class="panel">
        <dl>
          <dt>{{ ALERTS.code }}</dt><dd class="mono">{{ alert.participant_id ?? ALERTS.withdrawn }}</dd>
          <dt>{{ ALERTS.category }}</dt><dd>{{ categoryLabel(alert.category) }}</dd>
          <dt>{{ ALERTS.severity }}</dt><dd>{{ SEVERITY_LABEL[alert.severity] }}</dd>
          <dt>{{ ALERTS.status }}</dt><dd data-test="status">{{ STATUS_LABEL[alert.status] }}</dd>
          <dt>{{ ALERTS.blocks }}</dt><dd>{{ alert.blocks_feedback ? ALERTS.yes : ALERTS.no }}</dd>
          <dt>{{ ALERTS.source }}</dt><dd>{{ SOURCE_LABEL[alert.source] }}</dd>
          <dt>{{ ALERTS.created }}</dt><dd>{{ formatTime(alert.created_at) }}</dd>
        </dl>
        <p><a href="#" aria-disabled="true" class="muted" @click.prevent>{{ DETAIL.sop }}</a></p>
      </div>

      <h2>{{ DETAIL.timeline }}</h2>
      <table>
        <tbody>
          <tr v-for="(e, i) in alert.events" :key="i" data-test="event">
            <td>{{ formatTime(e.at) }}</td>
            <td>{{ EVENT_LABEL[e.event] ?? e.event }}<template v-if="e.count"> · {{ DETAIL.count(e.count) }}</template></td>
            <td><template v-if="e.to_status">{{ e.from_status ? STATUS_LABEL[e.from_status] + ' → ' : '' }}{{ STATUS_LABEL[e.to_status] }}</template></td>
            <td>{{ e.actor_role ? ROLE_LABEL[e.actor_role] : '' }}</td>
          </tr>
        </tbody>
      </table>

      <template v-if="alert.status !== 'closed'">
        <h2><label for="alert-note">{{ DETAIL.note }}</label></h2>
        <textarea id="alert-note" v-model="note" :maxlength="MAX_NOTE" />
        <div class="row actions">
          <button v-if="alert.status === 'new'" type="button" class="primary" :disabled="busy" @click="take">{{ DETAIL.take }}</button>
          <button type="button" :disabled="busy" @click="close">{{ DETAIL.close }}</button>
          <template v-if="alert.severity === 'medium' && !alert.blocks_feedback">
            <button type="button" :disabled="busy" @click="escalate">{{ DETAIL.escalate }}</button>
            <span class="muted">{{ DETAIL.escalateHint }}</span>
          </template>
        </div>
      </template>
      <p v-else class="muted">{{ DETAIL.closed }}<template v-if="alert.note"> {{ alert.note }}</template></p>
    </template>
  </section>
</template>

<style scoped>
h1 { margin-top: 12px; }
.actions { margin-top: 12px; }
</style>
