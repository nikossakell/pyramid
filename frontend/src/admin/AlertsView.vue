<script setup lang="ts">
// A01 Ειδοποιήσεις: κωδικός + κατηγορία + προτεραιότητα + κατάσταση. Φίλτρα, σελίδες (X-Total-Count), ανανέωση κάθε 60 s.
// Όπως στο email: μη αναγνωσμένη = λευκή, έντονη, με μπλε μπάρα· αναγνωσμένη (ανοίχτηκε από αυτόν τον λογαριασμό μετά
// την τελευταία δραστηριότητα) = αχνό φόντο. Κινητό: κάρτες. Το πλάτος των στηλών είναι σταθερό (table-layout: fixed).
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
const loaded = ref(false)                // η σελιδοποίηση εμφανίζεται μετά τα δεδομένα: δεν σπρώχνεται κάτω όταν έρθουν
let timer: ReturnType<typeof setInterval> | null = null

const unread = computed(() => items.value.filter((a) => a.read === false).length)
const range = computed(() => total.value === 0 ? '' : ALERTS.range(offset.value + 1, offset.value + items.value.length, total.value))

async function load(): Promise<void> {
  loading.value = true
  try {
    const page = await adminApi.alerts({ status: status.value || undefined, severity: severity.value || undefined,
      category: category.value || undefined, limit: PAGE, offset: offset.value })
    items.value = page.items
    total.value = page.total
    failed.value = false
    loaded.value = true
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
    <div class="head">
      <h1>{{ ALERTS.title }}</h1>
      <span v-if="unread" class="badge badge--new" data-test="unread-count">{{ ALERTS.unreadCount(unread) }}</span>
    </div>
    <div class="filters">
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
      <div class="refresh">
        <button type="button" :disabled="loading" @click="load">{{ ALERTS.refresh }}</button>
        <span class="muted">{{ ALERTS.autoRefresh }}</span>
      </div>
    </div>
    <div v-if="failed" class="error" role="alert">{{ LOAD_ERROR }}</div>
    <table v-if="items.length" class="rtable alerts">
      <colgroup><col class="c-cat"><col class="c-sev"><col class="c-status"><col class="c-code"><col class="c-src"><col class="c-time"></colgroup>
      <thead>
        <tr><th>{{ ALERTS.category }}</th><th>{{ ALERTS.severity }}</th><th>{{ ALERTS.status }}</th><th>{{ ALERTS.code }}</th>
          <th>{{ ALERTS.source }}</th><th>{{ ALERTS.created }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="a in items" :key="a.id" class="clickable" :class="a.read ? 'is-read' : 'is-unread'" tabindex="0" data-test="alert-row"
            :aria-label="a.read ? undefined : `${ALERTS.unread}: ${categoryLabel(a.category)}`" @click="open(a)" @keydown.enter="open(a)">
          <td class="cat">
            <div class="cat__in">
              <span class="dot" aria-hidden="true" />
              <span class="cat__text">{{ categoryLabel(a.category) }}</span>
              <span v-if="a.help_messages_count" class="badge badge--msg" data-test="msg-badge">✉ {{ ALERTS.message }}</span>
            </div>
          </td>
          <td :data-label="ALERTS.severity"><span class="badge" :class="{ 'badge--high': a.severity === 'high' }">{{ SEVERITY_LABEL[a.severity] }}</span></td>
          <td :data-label="ALERTS.status"><span class="badge" :class="{ 'badge--new': a.status === 'new' }">{{ STATUS_LABEL[a.status] }}</span></td>
          <td :data-label="ALERTS.code" class="mono code">{{ a.participant_id ?? ALERTS.withdrawn }}</td>
          <td :data-label="ALERTS.source">{{ SOURCE_LABEL[a.source] }}</td>
          <td :data-label="ALERTS.created">{{ formatTime(a.created_at) }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="!failed && !loading" class="muted">{{ ALERTS.empty }}</p>
    <div v-if="loaded && total > 0" class="pager">
      <button type="button" :disabled="offset === 0" @click="page(-1)">{{ ALERTS.prev }}</button>
      <span data-test="range">{{ range }}</span>
      <button type="button" :disabled="offset + items.length >= total" @click="page(1)">{{ ALERTS.next }}</button>
    </div>
  </section>
</template>

<style scoped>
.head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
.head h1 { margin: 0; }
.filters { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px 16px; align-items: end; margin-bottom: 16px; }
.filters label { display: flex; flex-direction: column; gap: 4px; font-size: 14px; font-weight: 600; color: var(--c-muted); }
.filters select { width: 100%; color: var(--c-text); font-size: 16px; font-weight: 400; }
.refresh { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; grid-column: 1 / -1; }
.refresh .muted { font-size: 14px; }
.pager { display: grid; grid-template-columns: 1fr auto 1fr; gap: 12px; align-items: center; margin-top: 16px; }
.pager > :first-child { justify-self: start; }
.pager > :last-child { justify-self: end; }
.pager span { text-align: center; font-variant-numeric: tabular-nums; }

/* Μη αναγνωσμένη / αναγνωσμένη (email). Το βάρος των γραμμάτων αλλάζει μόνο στην κατηγορία, σε στήλη σταθερού πλάτους. */
.alerts { table-layout: fixed; }
.c-cat { width: 34%; } .c-sev { width: 11%; } .c-status { width: 13%; } .c-code { width: 18%; } .c-src { width: 12%; } .c-time { width: 12%; }
.alerts td { overflow: hidden; }
.code { white-space: nowrap; text-overflow: ellipsis; }
.cat__in { display: flex; align-items: center; gap: 6px 10px; flex-wrap: wrap; flex: 1; text-align: left; }
.dot { flex: none; width: 10px; height: 10px; border-radius: 999px; background: transparent; }
.is-unread { background: var(--c-surface); box-shadow: inset 4px 0 0 var(--c-accent); }
.is-unread .dot { background: var(--c-accent); }
.is-unread .cat__text { font-weight: 700; }
.is-read { background: var(--c-read); color: var(--c-muted); }
.is-read .badge { background: transparent; }
@media (max-width: 719.98px) {
  .alerts { table-layout: auto; }
  .alerts .cat { padding: 6px 0 10px; font-size: 17px; }
  .alerts .cat__in { justify-content: flex-start; }
  .alerts tr.is-unread { border-left: 5px solid var(--c-accent); box-shadow: 0 1px 3px rgba(0, 0, 0, .08); }
  .alerts tr.is-read { background: var(--c-read); border-color: transparent; }
  .code { white-space: normal; }
  .pager { grid-template-columns: 1fr 1fr; }
  .pager span { grid-column: 1 / -1; grid-row: 1; }
  .pager button { width: 100%; }
}
</style>
