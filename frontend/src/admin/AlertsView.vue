<script setup lang="ts">
// A01 Ειδοποιήσεις: κωδικός + κατηγορία + προτεραιότητα + κατάσταση. Φίλτρα, σελίδες (X-Total-Count), ανανέωση κάθε 60 s.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ALERTS, CATEGORY_LABEL, LOAD_ERROR, SEVERITY_LABEL, SOURCE_LABEL, STATUS_LABEL, categoryLabel, formatTime } from './copy'
import { ALERTS_REFRESH_MS, adminApi, type AlertRow } from './api'

const PAGE = 50

const router = useRouter()
const status = ref('')
const severity = ref('')
const category = ref('')
const offset = ref(0)
const items = ref<AlertRow[]>([])
const total = ref(0)
const failed = ref(false)
const loading = ref(false)
let timer: ReturnType<typeof setInterval> | null = null

const range = computed(() => total.value === 0 ? '' : ALERTS.range(offset.value + 1, offset.value + items.value.length, total.value))

async function load(): Promise<void> {
  loading.value = true
  try {
    const page = await adminApi.alerts({ status: status.value || undefined, severity: severity.value || undefined,
      category: category.value || undefined, limit: PAGE, offset: offset.value })
    items.value = page.items
    total.value = page.total
    failed.value = false
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}

watch([status, severity, category], () => { offset.value = 0; load() })
function page(delta: number): void {
  offset.value = Math.max(0, offset.value + delta * PAGE)
  load()
}
const open = (a: AlertRow) => router.push({ name: 'console-alert', params: { id: a.id } })

onMounted(() => { load(); timer = setInterval(load, ALERTS_REFRESH_MS) })
onBeforeUnmount(() => { if (timer) clearInterval(timer) })
</script>

<template>
  <section>
    <h1>{{ ALERTS.title }}</h1>
    <div class="row filters">
      <label>{{ ALERTS.status }}
        <select v-model="status" data-test="f-status">
          <option value="">{{ ALERTS.all }}</option>
          <option v-for="(t, k) in STATUS_LABEL" :key="k" :value="k">{{ t }}</option>
        </select>
      </label>
      <label>{{ ALERTS.severity }}
        <select v-model="severity" data-test="f-severity">
          <option value="">{{ ALERTS.all }}</option>
          <option v-for="(t, k) in SEVERITY_LABEL" :key="k" :value="k">{{ t }}</option>
        </select>
      </label>
      <label>{{ ALERTS.category }}
        <select v-model="category" data-test="f-category">
          <option value="">{{ ALERTS.all }}</option>
          <option v-for="(t, k) in CATEGORY_LABEL" :key="k" :value="k">{{ t }}</option>
        </select>
      </label>
      <button type="button" :disabled="loading" @click="load">{{ ALERTS.refresh }}</button>
      <span class="muted">{{ ALERTS.autoRefresh }}</span>
    </div>
    <div v-if="failed" class="error" role="alert">{{ LOAD_ERROR }}</div>
    <table v-if="items.length">
      <thead>
        <tr><th>{{ ALERTS.code }}</th><th>{{ ALERTS.category }}</th><th>{{ ALERTS.severity }}</th><th>{{ ALERTS.status }}</th>
          <th>{{ ALERTS.blocks }}</th><th>{{ ALERTS.source }}</th><th>{{ ALERTS.created }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="a in items" :key="a.id" class="clickable" tabindex="0" data-test="alert-row" @click="open(a)" @keydown.enter="open(a)">
          <td class="mono">{{ a.participant_id ?? ALERTS.withdrawn }}</td>
          <td>{{ categoryLabel(a.category) }}</td>
          <td><span class="badge" :class="{ 'badge--high': a.severity === 'high' }">{{ SEVERITY_LABEL[a.severity] }}</span></td>
          <td><span class="badge" :class="{ 'badge--new': a.status === 'new' }">{{ STATUS_LABEL[a.status] }}</span></td>
          <td>{{ a.blocks_feedback ? ALERTS.yes : ALERTS.no }}</td>
          <td>{{ SOURCE_LABEL[a.source] }}</td>
          <td>{{ formatTime(a.created_at) }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="!failed && !loading" class="muted">{{ ALERTS.empty }}</p>
    <div class="row pager">
      <button type="button" :disabled="offset === 0" @click="page(-1)">{{ ALERTS.prev }}</button>
      <span data-test="range">{{ range }}</span>
      <button type="button" :disabled="offset + items.length >= total" @click="page(1)">{{ ALERTS.next }}</button>
    </div>
  </section>
</template>

<style scoped>
.filters { margin-bottom: 16px; }
.filters label { display: flex; gap: 6px; align-items: center; }
.pager { margin-top: 12px; }
</style>
