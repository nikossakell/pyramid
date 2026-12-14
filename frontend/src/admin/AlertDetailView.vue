<script setup lang="ts">
// A02 Λεπτομέρεια: χρονολόγιο (μόνο ρόλος, ποτέ label ή σημείωση ανά γεγονός), μία σημείωση για την ειδοποίηση,
// «Ανέλαβα» (in_progress), «Κλείσιμο» (closed), κλιμάκωση για μεσαία που δεν κρατά την ανατροφοδότηση, σύνδεσμος SOP.
// Μηνύματα του παιδιού προς την ομάδα (αν υπάρχουν) πρώτα. Το άνοιγμα τη σημειώνει αναγνωσμένη (server)· «Σήμανση ως μη
// αναγνωσμένη» γυρίζει στη λίστα.
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { ALERTS, DETAIL, EVENT_LABEL, FORBIDDEN, LOAD_ERROR, ROLE_LABEL, SEVERITY_LABEL, SOURCE_LABEL, STATUS_LABEL,
  categoryLabel, formatTime } from './copy'
import { adminApi, type AlertDetail } from './api'

const MAX_NOTE = 500
const route = useRoute()
const router = useRouter()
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
async function markUnread(): Promise<void> {
  busy.value = true
  try {
    await adminApi.markUnread(id.value)
    await router.push({ name: 'console-alerts' })
  } catch {
    error.value = LOAD_ERROR
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <section>
    <div class="top">
      <RouterLink :to="{ name: 'console-alerts' }" class="back">{{ DETAIL.back }}</RouterLink>
      <button type="button" :disabled="busy || !alert" data-test="mark-unread" @click="markUnread">{{ DETAIL.markUnread }}</button>
    </div>
    <h1>{{ DETAIL.title }}<template v-if="alert">: {{ categoryLabel(alert.category) }}</template></h1>
    <div v-if="error" class="error" role="alert">{{ error }}</div>
    <template v-if="alert">
      <section v-if="alert.help_messages?.length" class="messages" data-test="help-messages" aria-labelledby="msgs-title">
        <h2 id="msgs-title">✉ {{ DETAIL.messages }}</h2>
        <p class="notice">{{ DETAIL.messagesNote }}</p>
        <blockquote v-for="(m, i) in alert.help_messages" :key="i" class="msg" data-test="help-message">
          <p>{{ m.text }}</p>
          <footer class="muted">{{ formatTime(m.at) }}</footer>
        </blockquote>
      </section>

      <div class="panel">
        <dl>
          <dt>{{ ALERTS.code }}</dt><dd class="mono">{{ alert.participant_id ?? ALERTS.withdrawn }}</dd>
          <dt>{{ ALERTS.category }}</dt><dd>{{ categoryLabel(alert.category) }}</dd>
          <dt>{{ ALERTS.severity }}</dt><dd><span class="badge" :class="{ 'badge--high': alert.severity === 'high' }">{{ SEVERITY_LABEL[alert.severity] }}</span></dd>
          <dt>{{ ALERTS.status }}</dt><dd data-test="status">{{ STATUS_LABEL[alert.status] }}</dd>
          <dt>{{ ALERTS.blocks }}</dt><dd>{{ alert.blocks_feedback ? ALERTS.yes : ALERTS.no }}</dd>
          <dt>{{ ALERTS.source }}</dt><dd>{{ SOURCE_LABEL[alert.source] }}</dd>
          <dt>{{ ALERTS.created }}</dt><dd>{{ formatTime(alert.created_at) }}</dd>
        </dl>
        <p class="sop"><a href="#" aria-disabled="true" class="muted" @click.prevent>{{ DETAIL.sop }}</a></p>
      </div>

      <template v-if="alert.status !== 'closed'">
        <h2><label for="alert-note">{{ DETAIL.note }}</label></h2>
        <textarea id="alert-note" v-model="note" :maxlength="MAX_NOTE" />
        <div class="actions">
          <button v-if="alert.status === 'new'" type="button" class="primary" :disabled="busy" @click="take">{{ DETAIL.take }}</button>
          <button type="button" :disabled="busy" @click="close">{{ DETAIL.close }}</button>
          <template v-if="alert.severity === 'medium' && !alert.blocks_feedback">
            <button type="button" :disabled="busy" @click="escalate">{{ DETAIL.escalate }}</button>
            <span class="muted hint">{{ DETAIL.escalateHint }}</span>
          </template>
        </div>
      </template>
      <p v-else class="notice">{{ DETAIL.closed }}<template v-if="alert.note"> {{ alert.note }}</template></p>

      <h2>{{ DETAIL.timeline }}</h2>
      <table class="rtable timeline">
        <tbody>
          <tr v-for="(e, i) in alert.events" :key="i" data-test="event">
            <td class="when">{{ formatTime(e.at) }}</td>
            <td class="what">{{ EVENT_LABEL[e.event] ?? e.event }}<template v-if="e.count"> · {{ DETAIL.count(e.count) }}</template></td>
            <td><template v-if="e.to_status">{{ e.from_status ? STATUS_LABEL[e.from_status] + ' → ' : '' }}{{ STATUS_LABEL[e.to_status] }}</template></td>
            <td class="muted">{{ e.actor_role ? ROLE_LABEL[e.actor_role] : '' }}</td>
          </tr>
        </tbody>
      </table>
    </template>
  </section>
</template>

<style scoped>
.top { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
.back { display: inline-flex; align-items: center; min-height: 44px; font-weight: 600; text-decoration: none; }
.messages h2 { margin-top: 0; }
.msg { margin: 0 0 12px; padding: 14px 16px; background: #fffbea; border: 1.5px solid #d9a93a; border-radius: 10px;
  font-size: 17px; line-height: 1.55; white-space: pre-wrap; overflow-wrap: anywhere; }
.msg p { margin: 0 0 6px; }
.msg footer { font-size: 14px; }
.messages { margin-bottom: 24px; }
.sop { margin: 12px 0 0; }
.actions { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-top: 12px; }
.hint { flex-basis: 100%; font-size: 14px; }
.what { font-weight: 600; }
@media (max-width: 719.98px) {
  .actions button { flex: 1 1 100%; }
  .top button { width: 100%; }
  .rtable td.when { color: var(--c-muted); font-size: 14px; }
}
</style>
