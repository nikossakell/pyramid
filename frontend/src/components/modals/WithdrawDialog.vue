<script setup lang="ts">
// Ανάκληση συγκατάθεσης και διαγραφή λογαριασμού (Απόφαση 2026-12-13, docs/withdrawal.md). Ένα alertdialog, δύο βήματα:
// 1. «Είστε σίγουρος/η;»: μη αναστρέψιμο, όλα τα δεδομένα της εφαρμογής διαγράφονται, εναλλακτικά η ομάδα. «Όχι» με
//    την εστίαση (ασφαλής προεπιλογή) / «Ναι».
// 2. Ίδιο πλαίσιο: το κλειδί πρόσβασης (AccessKeyInput). Το κουμπί ενεργό μόνο με έγκυρη μορφή και σύνδεση.
//    403 key_mismatch → μήνυμα στο πεδίο· 429 → κλείδωμα «σε N λεπτά» (ίδιο όριο με το login)· εκτός σύνδεσης → κείμενο.
// Επιτυχία: το auth store σβήνει όλα τα δεδομένα της συσκευής και το component εκπέμπει `withdrawn` (→ τελική οθόνη).
// Το κλειδί δεν αποθηκεύεται πουθενά.
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import CenterDialog from '@/components/ui/CenterDialog.vue'
import AccessKeyInput from '@/components/ui/AccessKeyInput.vue'
import AppButton from '@/components/ui/AppButton.vue'
import { ApiError, OFFLINE } from '@/api/client'
import { isValidAccessKey } from '@/lib/accessKey'
import {
  WITHDRAW_CONFIRM_COPY, WITHDRAW_CONFIRM_TITLE, WITHDRAW_KEY_COPY, WITHDRAW_KEY_MISMATCH_COPY, WITHDRAW_OFFLINE_COPY,
  WITHDRAW_SUBMIT_COPY,
} from '@/lib/copy'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; withdrawn: [] }>()
const auth = useAuthStore()
const ui = useUiStore()

const step = ref<1 | 2>(1)
const key = ref('')
const error = ref<string | null>(null)
const lockedText = ref<string | null>(null)
const offlineError = ref(false)
const busy = ref(false)
let unlockTimer: ReturnType<typeof setTimeout> | null = null

const locked = computed(() => lockedText.value !== null)
const offline = computed(() => !ui.online || offlineError.value)
const canSubmit = computed(() => ui.online && !locked.value && !busy.value && isValidAccessKey(key.value))

function reset(): void {
  step.value = 1; key.value = ''; error.value = null; offlineError.value = false
}
watch(() => props.open, (o) => { if (!o) reset() })
watch(() => ui.online, (on) => { if (on) offlineError.value = false })
// Το «Ναι» φεύγει από το DOM: η εστίαση πάει στο πεδίο του κλειδιού (μένει μέσα στο πλαίσιο).
watch(step, async (s) => { if (s === 2) { await nextTick(); document.getElementById('access-key')?.focus() } })

function minutesText(seconds: number | null): string {
  const mins = Math.max(1, Math.ceil((seconds ?? 600) / 60))
  return mins === 1 ? 'σε ένα λεπτό' : `σε ${mins} λεπτά`
}

function close(): void { if (!busy.value) emit('close') }

async function submit(): Promise<void> {
  if (!canSubmit.value) return
  busy.value = true
  error.value = null
  offlineError.value = false
  try {
    await auth.withdraw(key.value)
    key.value = ''
    emit('withdrawn')
  } catch (e) {
    if (e instanceof ApiError && e.status === 403 && e.detail === 'key_mismatch') {
      error.value = WITHDRAW_KEY_MISMATCH_COPY
    } else if (e instanceof ApiError && e.status === 429) {
      lockedText.value = `Έγιναν πολλές προσπάθειες. Δοκίμασε ξανά ${minutesText(e.retryAfter)}.`
      key.value = ''
      unlockTimer = setTimeout(() => { lockedText.value = null }, (e.retryAfter ?? 600) * 1000)
    } else if (e instanceof ApiError && e.status === OFFLINE) {
      offlineError.value = true
    } else if (e instanceof ApiError && (e.status === 401 || e.status === 403)) {
      emit('close')                              // M09 / S19 / S21: τα αναλαμβάνει ο API client
    } else {
      ui.toast('Κάτι πήγε στραβά. Δοκίμασε ξανά σε λίγο.', 'error')
    }
  } finally {
    busy.value = false
  }
}

onBeforeUnmount(() => { if (unlockTimer) clearTimeout(unlockTimer) })
</script>

<template>
  <CenterDialog :open="open" labelled-by="withdraw-title" described-by="withdraw-desc" initial-focus="[data-autofocus]">
    <template v-if="step === 1">
      <h2 id="withdraw-title" class="t-title">{{ WITHDRAW_CONFIRM_TITLE }}</h2>
      <p id="withdraw-desc" class="t-body">{{ WITHDRAW_CONFIRM_COPY }}</p>
      <div class="two">
        <AppButton variant="secondary" data-autofocus @click="close">Όχι</AppButton>
        <AppButton variant="destructive" @click="step = 2">Ναι</AppButton>
      </div>
    </template>
    <form v-else class="form" @submit.prevent="submit">
      <h2 id="withdraw-title" class="t-title">{{ WITHDRAW_SUBMIT_COPY }}</h2>
      <p id="withdraw-desc" class="t-body">{{ WITHDRAW_KEY_COPY }}</p>
      <AccessKeyInput v-model="key" :error="error" :locked="locked" :locked-text="lockedText ?? undefined" @update:model-value="error = null" />
      <p v-if="offline" class="t-label offline" role="status">{{ WITHDRAW_OFFLINE_COPY }}</p>
      <div class="stack">
        <AppButton type="submit" variant="destructive" :disabled="!canSubmit" :loading="busy">{{ WITHDRAW_SUBMIT_COPY }}</AppButton>
        <AppButton variant="secondary" :disabled="busy" @click="close">Άκυρο</AppButton>
      </div>
    </form>
  </CenterDialog>
</template>

<style scoped>
.form { display: flex; flex-direction: column; gap: 14px; }
.two { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.stack { display: flex; flex-direction: column; gap: 8px; }
.offline { color: var(--color-text-muted); }
</style>
