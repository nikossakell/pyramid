/**
 * Διαγνωστικά ανάπτυξης: ενεργά ΜΟΝΟ αν ο server απαντά στο GET /diagnostics (DIAGNOSTICS=true, ποτέ σε production).
 * Δείχνουν σε ποιο βαθμό λειτουργεί κάθε κομμάτι: toasts ανά στάδιο της φωτογραφίας (συσκευή + server), κατάσταση του
 * Krikri στο feedback, και το πάνελ (DiagnosticsPanel). Τίποτα δεν αποθηκεύεται· καμία εικόνα, κανένα σκορ.
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ApiError } from '@/api/client'
import { getDiagnostics, type Diagnostics, type FeedbackDiagnostics, type Stage, type StageDiagnostics } from '@/api/diagnostics'
import { useUiStore } from './ui'

export type TraceLine = { where: 'συσκευή' | 'server' | 'Βοηθός'; stage: string; status: Stage['status']; detail?: string; ms?: number; model?: string | null }

const STAGE_LABEL: Record<string, string> = {
  format: 'Μορφή εικόνας',
  nsfw: 'NSFW φίλτρο',
  face: 'Face gate',
  food_gate: 'Binary classifier φαγητού',
  recognizer: 'Αναγνώριση',
  pipeline: 'Pipeline',
  risk: 'Λεξικό κινδύνου',
  retrieval: 'Ανάκτηση (RAG)',
  llm: 'Krikri',
  validator: 'Validator απάντησης',
  load: 'Φόρτωση Βοηθού',
}
const DETAIL_LABEL: Record<string, string> = {
  gate_only: 'gate-only, χωρίς μοντέλο αναγνώρισης',
  not_ready: 'το μοντέλο δεν είναι έτοιμο (απέτυχε η φόρτωση)',
  unavailable: 'το μοντέλο δεν φόρτωσε / είναι κάτω',
  busy: 'η ουρά του μοντέλου είναι γεμάτη',
  recognizer_timeout: 'timeout',
  recognizer_error: 'σφάλμα του μοντέλου',
  recognizer_missing: 'δεν έχει ρυθμιστεί',
  missing: 'δεν φορτώθηκε',
}
const REASON_LABEL: Record<string, string> = {
  nsfw_missing: 'το NSFW φίλτρο δεν φορτώθηκε',
  face_missing: 'το face gate (server) δεν φορτώθηκε',
  food_gate_missing: 'ο binary classifier (server) δεν φορτώθηκε',
  recognizer_missing: 'PHOTO_RECOGNIZER=none',
  recognizer_not_ready: 'ο recognizer δεν φόρτωσε (και PHOTO_RECOGNIZER_FALLBACK=false)',
  recognizer_unavailable: 'ο recognizer είναι κάτω',
  suspended: 'αναστολή φωτογραφίας για αυτόν τον κωδικό',
}
// Krikri: γιατί εμφανίζεται το σταθερό κείμενο
const LLM_REASON: Record<string, string> = {
  pending: 'σε εξέλιξη στο παρασκήνιο',
  no_client: 'δεν έχει ρυθμιστεί (LLM_BASE_URL / LLM_MODEL)',
  not_approved: 'δεν υπάρχει εγκεκριμένο κείμενο (PRESENTER_MODE=approved)',
  timeout: 'timeout (PRESENTER_TIMEOUT_SECONDS)',
  error: 'σφάλμα κλήσης (server κάτω;)',
  busy: 'απασχολημένο',
  validator: 'το κείμενο απορρίφθηκε από τον validator',
  safety: 'σταθερό κείμενο λόγω ασφάλειας',
  queue_full: 'η ουρά είναι γεμάτη',
}
const ASK_DETAIL: Record<string, string> = {
  support: 'μήνυμα υποστήριξης, το μοντέλο δεν κλήθηκε',
  sensitive: 'ευαίσθητο θέμα (F5), το μοντέλο δεν κλήθηκε',
  timeout: 'timeout (ASK_TIMEOUT_SECONDS)',
  error: 'σφάλμα κλήσης (Ollama κάτω;)',
  busy: 'απασχολημένο',
  not_configured: 'το LLM δεν έχει ρυθμιστεί',
  llm_not_configured: 'το LLM δεν έχει ρυθμιστεί (LLM_BASE_URL / LLM_MODEL)',
}

export const stageLabel = (s: string, model?: string | null) =>
  (STAGE_LABEL[s] ?? s) + (s === 'recognizer' && model && model !== 'gate_only' ? ` ${model.split('@')[0]}` : '')
export const detailLabel = (d?: string) => (d ? DETAIL_LABEL[d] ?? d : '')
export const reasonLabel = (r: string) => REASON_LABEL[r] ?? r
export const llmReasonLabel = (r: string | null) => (r ? LLM_REASON[r] ?? r : '')

export const useDiagnosticsStore = defineStore('diagnostics', () => {
  const enabled = ref(false)
  const data = ref<Diagnostics | null>(null)
  const error = ref<string | null>(null)
  const lastPhoto = ref<TraceLine[]>([])
  const lastFeedback = ref<FeedbackDiagnostics | null>(null)
  const lastAsk = ref<TraceLine[]>([])
  const panelOpen = ref(false)
  let lastFeedbackKey = ''
  let warned = false

  /** Μετά το login και σε κάθε άνοιγμα του πάνελ. 404 = απενεργοποιημένα (σιωπηλά). */
  async function load(): Promise<void> {
    try {
      data.value = await getDiagnostics()
      enabled.value = true
      error.value = null
      if (!warned) { warned = true; startupWarnings() }
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) { enabled.value = false; return }
      if (enabled.value) error.value = e instanceof ApiError ? `${e.status} ${e.detail}` : 'σφάλμα'
    }
  }

  function startupWarnings(): void {
    const ui = useUiStore()
    const d = data.value
    if (!d) return
    if (d.env_overrides.length) ui.toast(`Διαγνωστικά: το περιβάλλον του shell υπερισχύει του .env για ${d.env_overrides.join(', ')}`, 'error')
    if (d.database !== 'ok') ui.toast('Διαγνωστικά: η βάση δεν απαντά', 'error')
    if (!d.foods) ui.toast('Διαγνωστικά: ο πίνακας τροφίμων είναι άδειος (make seed)', 'error')
    if (!d.photo.available) ui.toast(`Διαγνωστικά: φωτογραφία μη διαθέσιμη: ${d.photo.unavailable_reasons.map(reasonLabel).join('; ')}`, 'error')
    else if (d.photo.recognizer_mode === 'olivegemma' && !d.photo.recognizer_ready) ui.toast('Διαγνωστικά: το OliveGemma δεν φόρτωσε, η φωτογραφία λειτουργεί μόνο με τα gates', 'error')
    if (d.llm.status === 'unavailable') ui.toast(`Διαγνωστικά: το Krikri (${d.llm.model}) δεν απαντά`, 'error')
  }

  function toastLine(l: TraceLine): void {
    const ui = useUiStore()
    const kind = l.status === 'passed' || l.status === 'ok' ? 'success' : l.status === 'skipped' ? 'info' : 'error'
    const verdict = { passed: 'πέρασε', ok: 'OK', skipped: 'παραλείφθηκε', rejected: 'απέρριψε', error: 'απέτυχε' }[l.status]
    const extra = [detailLabel(l.detail), l.ms ? `${Math.round(l.ms)} ms` : ''].filter(Boolean).join(', ')
    ui.toast(`${stageLabel(l.stage, l.model)} (${l.where}): ${verdict}${extra ? ` (${extra})` : ''}`, kind)
  }

  /** Βήμα στη συσκευή (face / food gate του browser), πριν σταλεί οτιδήποτε. */
  function device(stage: string, status: Stage['status'], detail?: string): void {
    if (!enabled.value) return
    if (stage === 'face') lastPhoto.value = []                // νέα φωτογραφία
    const line: TraceLine = { where: 'συσκευή', stage, status, detail }
    lastPhoto.value.push(line)
    toastLine(line)
  }

  /** Η απάντηση του /meals/photo (επιτυχία ή σφάλμα με σώμα). */
  function server(diag: StageDiagnostics | undefined | null): void {
    if (!enabled.value || !diag) return
    for (const s of diag.stages) {
      if (s.stage === 'format' && s.status === 'passed') continue
      const line: TraceLine = { where: 'server', stage: s.stage, status: s.status, detail: s.detail, ms: s.ms, model: s.model }
      lastPhoto.value.push(line)
      toastLine(line)
    }
    if (diag.unavailable?.length) useUiStore().toast(`Φωτογραφία μη διαθέσιμη: ${diag.unavailable.map(reasonLabel).join('; ')}`, 'error')
  }

  function serverFromError(e: unknown): void {
    if (e instanceof ApiError && e.body && typeof e.body === 'object') server((e.body as { diagnostics?: StageDiagnostics }).diagnostics)
  }

  /** Βοηθός: ένα toast ανά στάδιο (λεξικό κινδύνου, ανάκτηση, Krikri, validator). */
  function ask(stages: Stage[] | undefined | null): void {
    if (!enabled.value || !stages) return
    lastAsk.value = stages.map((s) => ({ where: 'Βοηθός' as const, stage: s.stage, status: s.status, ms: s.ms,
      detail: s.detail ? ASK_DETAIL[s.detail] ?? s.detail : undefined }))
    // Ένα toast ανά ερώτηση (όχι ένα ανά στάδιο: θα σκέπαζαν τη συνομιλία)· η ανάλυση είναι στο πάνελ.
    const ok = (st: string) => st === 'passed' || st === 'ok'
    const bad = lastAsk.value.find((l) => !ok(l.status) && l.status !== 'skipped')
    const parts = lastAsk.value.map((l) => `${stageLabel(l.stage)} ${ok(l.status) ? '✓' : '✗'}${l.detail ? ` (${l.detail})` : ''}${l.ms && l.ms > 1000 ? ` ${Math.round(l.ms / 1000)} s` : ''}`)
    useUiStore().toast(`Βοηθός: ${parts.join(' · ')}`, bad ? (bad.stage === 'risk' || bad.stage === 'retrieval' ? 'info' : 'error') : 'success')
  }
  function askError(e: unknown): void {
    if (!enabled.value) return
    if (e instanceof ApiError && e.body && typeof e.body === 'object') {
      const d = (e.body as { diagnostics?: { stages: Stage[] } }).diagnostics
      if (d) { ask(d.stages); return }
    }
    const what = e instanceof ApiError ? (e.status === 0 ? `${e.detail} (λήξη χρόνου ή εκτός σύνδεσης)` : `${e.status} ${e.detail}`) : 'σφάλμα'
    useUiStore().toast(`Βοηθός: ${what}`, 'error')
  }

  /** Feedback: ένα toast όταν αλλάζει η κατάσταση του Krikri (όχι σε κάθε φόρτωση). */
  function feedback(diag: FeedbackDiagnostics | undefined | null): void {
    if (!enabled.value || !diag) return
    lastFeedback.value = diag
    const key = JSON.stringify(diag)
    if (key === lastFeedbackKey) return
    lastFeedbackKey = key
    const ui = useUiStore()
    if (diag.mode === 'approved') { ui.toast('Krikri: PRESENTER_MODE=approved, μόνο εγκεκριμένα ή σταθερά κείμενα', 'info'); return }
    if (diag.llm === 'not_configured') { ui.toast('Krikri: δεν έχει ρυθμιστεί, εμφανίζονται σταθερά κείμενα', 'info'); return }
    const llm = diag.messages.filter((m) => m.source === 'llm').length
    const pending = diag.messages.filter((m) => m.reason === 'pending').length
    const failed = diag.messages.filter((m) => m.source !== 'llm' && m.reason !== 'pending')
    if (llm) ui.toast(`Krikri: ${llm}/${diag.messages.length} μηνύματα από το LLM`, 'success')
    if (pending) ui.toast(`Krikri: ${pending} μηνύματα σε παραγωγή στο παρασκήνιο, κάνε ανανέωση σε λίγο`, 'info')
    for (const r of new Set(failed.map((m) => m.reason))) ui.toast(`Krikri: σταθερό κείμενο, ${llmReasonLabel(r)}`, r === 'safety' ? 'info' : 'error')
  }

  return { enabled, data, error, lastPhoto, lastFeedback, lastAsk, panelOpen, load, device, server, serverFromError, feedback, ask, askError }
})
