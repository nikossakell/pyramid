<script setup lang="ts">
// A06 Ανακλήσεις (μόνο pi): χειροκίνητη ανάκληση συγκατάθεσης = διαγραφή λογαριασμού (2026-12-22: ΜΟΝΟ από εδώ, η
// εφαρμογή του παιδιού δεν έχει ανάκληση) και ιστορικό (κωδικός και ημερομηνία· τίποτα άλλο δεν έχει μείνει).
// Ασφάλειες: έγκυρος κωδικός, επιβεβαίωση ότι υπάρχει αίτημα, τελικό window.confirm με τον κωδικό.
import { computed, onMounted, ref } from 'vue'
import { ApiError } from '@/api/client'
import { ALERTS, FORBIDDEN, LOAD_ERROR, WITHDRAWALS, formatTime } from './copy'
import { adminApi, type Withdrawal } from './api'

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/

const items = ref<Withdrawal[]>([])
const codes = ref<string[]>([])
const failed = ref(false)
const code = ref('')
const ack = ref(false)
const busy = ref(false)
const error = ref<string | null>(null)
const done = ref(false)

const normalized = computed(() => code.value.trim().toLowerCase())
const canSubmit = computed(() => UUID.test(normalized.value) && ack.value && !busy.value)

async function load(): Promise<void> {
  try { items.value = await adminApi.withdrawals(); failed.value = false } catch { failed.value = true }
  try { codes.value = (await adminApi.participants()).map((p) => p.participant_id) } catch { codes.value = [] }
}

async function submit(): Promise<void> {
  if (!canSubmit.value) return
  const pid = normalized.value
  if (!window.confirm(WITHDRAWALS.confirm(pid))) return
  busy.value = true
  error.value = null
  done.value = false
  try {
    await adminApi.withdraw(pid)
    done.value = true
    code.value = ''
    ack.value = false
  } catch (e) {
    const status = e instanceof ApiError ? e.status : 0
    error.value = status === 404 ? WITHDRAWALS.notFound : status === 409 ? WITHDRAWALS.already
      : status === 403 ? FORBIDDEN : WITHDRAWALS.failed
  } finally {
    busy.value = false
    await load()
  }
}
onMounted(load)
</script>

<template>
  <section>
    <h1>{{ WITHDRAWALS.title }}</h1>

    <form class="panel withdraw" data-test="withdraw-form" @submit.prevent="submit">
      <h2 class="withdraw__title">{{ WITHDRAWALS.formTitle }}</h2>
      <p class="muted">{{ WITHDRAWALS.formNote }}</p>
      <label for="withdraw-code" class="withdraw__label">{{ WITHDRAWALS.code }}</label>
      <input id="withdraw-code" v-model="code" class="mono withdraw__input" type="text" list="withdraw-codes" autocomplete="off"
             spellcheck="false" autocapitalize="off" maxlength="36" aria-describedby="withdraw-code-hint" :disabled="busy"
             data-test="withdraw-code" />
      <datalist id="withdraw-codes"><option v-for="c in codes" :key="c" :value="c" /></datalist>
      <p id="withdraw-code-hint" class="muted withdraw__hint">{{ WITHDRAWALS.codeHint }}</p>
      <label class="withdraw__ack">
        <input v-model="ack" type="checkbox" :disabled="busy" data-test="withdraw-ack" />
        <span>{{ WITHDRAWALS.ack }}</span>
      </label>
      <div v-if="error" class="error" role="alert">{{ error }}</div>
      <div v-if="done" class="notice" role="status" data-test="withdraw-done">{{ WITHDRAWALS.done }}</div>
      <div class="row">
        <button type="submit" class="danger" :disabled="!canSubmit" data-test="withdraw-submit">
          {{ busy ? WITHDRAWALS.busy : WITHDRAWALS.submit }}
        </button>
      </div>
    </form>

    <h2>{{ WITHDRAWALS.list }}</h2>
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

<style scoped>
.withdraw { display: flex; flex-direction: column; gap: 10px; max-width: 640px; }
.withdraw p { margin: 0; }
.withdraw__title { margin: 0; }
.withdraw__label { font-weight: 600; }
.withdraw__input { width: 100%; min-height: 44px; border: 1px solid #b6bec7; border-radius: 8px; padding: 0 12px; background: var(--c-surface); }
.withdraw__input:focus-visible, .withdraw__ack input:focus-visible { outline: 3px solid #4c8bf5; outline-offset: 2px; }
.withdraw__hint { font-size: 14px; }
.withdraw__ack { display: flex; gap: 10px; align-items: flex-start; min-height: 44px; padding-top: 4px; cursor: pointer; }
.withdraw__ack input { flex: none; width: 20px; height: 20px; margin: 2px 0 0; }
/* επικίνδυνη ενέργεια: κόκκινο, ίδιο ύψος και βάρος με τα άλλα κουμπιά */
.danger { background: var(--c-high); color: #fff; border-color: var(--c-high); }
.danger:hover:not(:disabled) { background: #6f222b; }
</style>
