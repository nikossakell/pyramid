<script setup lang="ts">
// Διαγνωστικά ανάπτυξης (μόνο αν ο server έχει DIAGNOSTICS=true): κουμπί σε γωνία + sheet με την κατάσταση κάθε κομματιού,
// το ίχνος της τελευταίας φωτογραφίας (συσκευή + server) και την κατάσταση του Krikri στο τελευταίο feedback.
import { computed } from 'vue'
import BottomSheet from './BottomSheet.vue'
import { gateStatus } from '@/ml/foodGate'
import { faceStatus } from '@/ml/faceGate'
import type { Diagnostics } from '@/api/diagnostics'
import { llmReasonLabel, reasonLabel, stageLabel, detailLabel, useDiagnosticsStore } from '@/stores/diagnostics'

const diag = useDiagnosticsStore()
type Row = { label: string; ok: boolean | null; note?: string }

const rows = computed<Row[]>(() => {
  const d = diag.data
  if (!d) return []
  const p = d.photo
  const comp = (k: string, label: string): Row => ({ label, ok: p.components[k] === 'real', note: p.components[k] === 'real' ? 'φορτώθηκε' : 'λείπει' })
  const rec: Row = p.recognizer_mode === 'none'
    ? { label: 'Αναγνώριση', ok: false, note: 'PHOTO_RECOGNIZER=none' }
    : p.recognizer_mode === 'gate_only'
      ? { label: 'Αναγνώριση', ok: null, note: 'gate-only: το παιδί γράφει τι είναι' }
      : { label: `Αναγνώριση (${p.recognizer_model ?? p.recognizer_mode})`, ok: p.recognizer_ready ? (p.recognizer_loaded ? true : null) : false,
          note: !p.recognizer_ready ? `δεν φόρτωσε${p.recognizer_fallback ? ', fallback σε gate-only' : ''}` : p.recognizer_loaded ? 'φορτωμένο' : 'φορτώνει στο πρώτο αίτημα' }
  const dev = (s: string) => ({ ok: s === 'ready' ? true : s === 'idle' || s === 'loading' ? null : false, note: s })
  return [
    { label: 'Βάση δεδομένων', ok: d.database === 'ok', note: d.database },
    { label: 'Πίνακας τροφίμων', ok: d.foods > 0, note: `${d.foods} τρόφιμα` },
    { label: 'Face gate (συσκευή)', ...dev(faceStatus.value) },
    { label: 'Binary classifier (συσκευή)', ...dev(gateStatus.value) },
    comp('nsfw', 'NSFW φίλτρο (server)'),
    comp('face', 'Face gate (server)'),
    comp('food_gate', 'Binary classifier (server)'),
    rec,
    { label: 'Φωτογραφία συνολικά', ok: p.available, note: p.available ? 'διαθέσιμη' : p.unavailable_reasons.map(reasonLabel).join('; ') },
    { label: `Krikri${d.llm.model ? ` (${d.llm.model})` : ''}`, ok: d.llm.status === 'ok' ? true : d.llm.status === 'not_configured' ? null : false,
      note: d.llm.status === 'ok' ? `απαντά · timeout ${d.llm.timeout_s}s` : d.llm.status === 'not_configured' ? 'δεν έχει ρυθμιστεί' : 'δεν απαντά' },
    askRow(d.ask),
  ]
})

function askRow(a: Diagnostics['ask']): Row {
  if (!a || a.state === 'disabled') return { label: 'Βοηθός (RAG)', ok: null, note: 'ASK_ENABLED=false' }
  if (a.state === 'failed') return { label: 'Βοηθός (RAG)', ok: false, note: `δεν φόρτωσε: ${a.failure}` }
  const draft = a.allow_draft ? ' · draft πηγές' : ''
  if (!a.index_present) return { label: 'Βοηθός (RAG)', ok: false, note: 'λείπει το ευρετήριο (make rag)' }
  return { label: 'Βοηθός (RAG)', ok: a.state === 'ready' ? true : null, note: (a.state === 'ready' ? 'φορτωμένος' : 'φορτώνει στην 1η ερώτηση') + draft }
}
const mark = (ok: boolean | null) => (ok === true ? '✓' : ok === false ? '✗' : '–')
function open(): void { diag.panelOpen = true; diag.load() }
</script>

<template>
  <button v-if="diag.enabled" type="button" class="fab" aria-label="Διαγνωστικά" @click="open">Διαγνωστικά</button>
  <BottomSheet :open="diag.panelOpen" title="Διαγνωστικά" close-button @close="diag.panelOpen = false">
    <div class="body">
      <p v-if="diag.error" class="warn">Το /diagnostics απέτυχε: {{ diag.error }}</p>
      <p v-if="diag.data?.env_overrides.length" class="warn">
        Το περιβάλλον του shell υπερισχύει του .env για: <b>{{ diag.data.env_overrides.join(', ') }}</b>.
        Ξεκίνα το backend από νέο τερματικό ή κάνε <code>unset</code> αυτές τις μεταβλητές.
      </p>
      <h3>Κατάσταση</h3>
      <ul>
        <li v-for="r in rows" :key="r.label" :class="r.ok === true ? 'ok' : r.ok === false ? 'bad' : 'mid'">
          <span class="m">{{ mark(r.ok) }}</span><span class="l">{{ r.label }}</span><span class="n">{{ r.note }}</span>
        </li>
      </ul>
      <h3>Τελευταία φωτογραφία</h3>
      <p v-if="!diag.lastPhoto.length" class="muted">Καμία ακόμα.</p>
      <ul v-else>
        <li v-for="(l, i) in diag.lastPhoto" :key="i" :class="l.status === 'passed' || l.status === 'ok' ? 'ok' : l.status === 'skipped' ? 'mid' : 'bad'">
          <span class="m">{{ mark(l.status === 'passed' || l.status === 'ok' ? true : l.status === 'skipped' ? null : false) }}</span>
          <span class="l">{{ stageLabel(l.stage, l.model) }} ({{ l.where }})</span>
          <span class="n">{{ l.status }}{{ l.detail ? ` · ${detailLabel(l.detail)}` : '' }}{{ l.ms ? ` · ${Math.round(l.ms)} ms` : '' }}</span>
        </li>
      </ul>
      <h3>Τελευταία ερώτηση στον Βοηθό</h3>
      <p v-if="!diag.lastAsk.length" class="muted">Καμία ακόμα.</p>
      <ul v-else>
        <li v-for="(l, i) in diag.lastAsk" :key="i" :class="l.status === 'passed' || l.status === 'ok' ? 'ok' : l.status === 'skipped' ? 'mid' : 'bad'">
          <span class="m">{{ mark(l.status === 'passed' || l.status === 'ok' ? true : l.status === 'skipped' ? null : false) }}</span>
          <span class="l">{{ stageLabel(l.stage) }}</span>
          <span class="n">{{ l.status }}{{ l.detail ? ` · ${l.detail}` : '' }}{{ l.ms ? ` · ${Math.round(l.ms)} ms` : '' }}</span>
        </li>
      </ul>
      <h3>Τελευταίο feedback (Krikri)</h3>
      <p v-if="!diag.lastFeedback" class="muted">Δεν φορτώθηκε ακόμα (άνοιξε την αρχική).</p>
      <ul v-else>
        <li v-for="(m, i) in diag.lastFeedback.messages" :key="i" :class="m.source === 'llm' || m.source === 'approved' ? 'ok' : m.reason === 'pending' ? 'mid' : 'bad'">
          <span class="m">{{ m.source === 'llm' || m.source === 'approved' ? '✓' : m.reason === 'pending' ? '…' : '✗' }}</span>
          <span class="l">Μήνυμα {{ i + 1 }}</span>
          <span class="n">{{ m.source === 'llm' ? 'από το LLM' : m.source === 'approved' ? 'εγκεκριμένο κείμενο' : `σταθερό · ${llmReasonLabel(m.reason)}` }}</span>
        </li>
        <li v-if="!diag.lastFeedback.messages.length" class="mid"><span class="m">–</span><span class="l">Κανένα μήνυμα σήμερα</span></li>
      </ul>
    </div>
  </BottomSheet>
</template>

<style scoped>
.fab { position: fixed; left: 12px; bottom: calc(96px + var(--safe-bottom, 0px)); z-index: 65; height: 32px; padding: 0 12px; border: 0; border-radius: 999px;
  background: #000; color: #fff; font-size: 12px; font-weight: 700; opacity: .75; }
.fab:hover { opacity: 1; }
@media (min-width: 1024px) { .fab { bottom: 12px; left: 50%; transform: translateX(-50%); } }
.body { display: flex; flex-direction: column; gap: 8px; padding-bottom: 16px; }
h3 { margin: 12px 0 0; font-size: 15px; }
ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; }
li { display: grid; grid-template-columns: 20px minmax(0, 1fr) minmax(0, 1.2fr); gap: 8px; font-size: 14px; align-items: baseline; }
.m { font-weight: 800; }
.ok .m { color: var(--color-positive, #2e7d32); }
.bad .m { color: #c62828; }
.mid .m { color: #888; }
.n { color: var(--color-text-muted, #666); overflow-wrap: anywhere; }
.warn { background: #fff3cd; color: #5c4400; border-radius: 12px; padding: 8px 12px; font-size: 14px; }
.muted { color: #888; font-size: 14px; }
</style>
