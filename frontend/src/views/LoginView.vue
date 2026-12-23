<script setup lang="ts">
// S02 Είσοδος με κλειδί (ΚΡΑΤΑ). α κενό · β λάθος κλειδί (401, ίδιο μήνυμα για κάθε αποτυχία) · γ κλείδωμα (429 + Retry-After,
// «σε N λεπτά», χωρίς αντίστροφη μέτρηση) · δ εκτός σύνδεσης (κουμπί ανενεργό) · ε «Δεν έχω κλειδί» (sheet, χωρίς εγγραφή).
// 403 not_yet_available → S21 και 403 study_ended → S19 τα κάνει ο API client. Το κλειδί δεν αποθηκεύεται πουθενά.
// Κλειδί προσωπικού (Απόφαση 2026-12-13): στην ίδια οθόνη, βήμα 6ψήφιου κωδικού TOTP. Λάθος κωδικός · κλείδωμα (429) ·
// λήξη του βήματος (5 λεπτά ή 401 mfa_expired) → πίσω στο κλειδί. Η κονσόλα (src/admin) φορτώνεται μόνο μετά την επιτυχία.
// Το βήμα κωδικού είναι ΞΕΧΩΡΙΣΤΟ πάνελ (ναυτικό μπλε, «Το κλειδί είναι σωστό», «Βήμα 2 από 2»), ώστε να μη μοιάζει με
// σφάλμα του κλειδιού: 6 κουτιά ψηφίων (ένα πραγματικό input από κάτω), αντίστροφη μέτρηση, αυτόματη υποβολή στα 6 ψηφία.
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import LogoMark from '@/components/ui/LogoMark.vue'
import AccessKeyInput from '@/components/ui/AccessKeyInput.vue'
import AppButton from '@/components/ui/AppButton.vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import Icon from '@/components/ui/Icon.vue'
import { ApiError } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useMeStore } from '@/stores/me'
import { useUiStore } from '@/stores/ui'
import { STAFF_CODE_BACK, STAFF_CODE_COPY, STAFF_CODE_EXPIRED, STAFF_CODE_KEY_OK, STAFF_CODE_LABEL, STAFF_CODE_STEP,
  STAFF_CODE_SUBMIT, STAFF_CODE_TITLE, STAFF_CODE_WRONG, staffCodeLocked, staffCodeTimeLeft } from '@/lib/copy'

const router = useRouter()
const auth = useAuthStore()
const me = useMeStore()
const ui = useUiStore()

const key = ref('')
const error = ref<string | null>(null)
const lockedText = ref<string | null>(null)
const busy = ref(false)
const noKeyOpen = ref(false)
let unlockTimer: ReturnType<typeof setTimeout> | null = null

// Βήμα κωδικού (μόνο για κλειδί προσωπικού)
const mfaToken = ref<string | null>(null)
const code = ref('')
const codeError = ref<string | null>(null)
const codeLocked = ref<string | null>(null)
const keyNotice = ref<string | null>(null)
let mfaTimer: ReturnType<typeof setTimeout> | null = null
let tickTimer: ReturnType<typeof setInterval> | null = null
const mfaDeadline = ref(0)
const now = ref(Date.now())
const codeInput = ref<HTMLInputElement | null>(null)
const codeFocused = ref(false)
const secondsLeft = computed(() => Math.max(0, Math.ceil((mfaDeadline.value - now.value) / 1000)))
const DIGITS = 6
const canSubmitCode = computed(() => ui.online && /^\d{6}$/.test(code.value) && !busy.value && codeLocked.value === null)

function stopTimers(): void {
  if (mfaTimer) clearTimeout(mfaTimer)
  if (tickTimer) clearInterval(tickTimer)
  mfaTimer = null
  tickTimer = null
}

function startCodeStep(token: string, expiresIn: number): void {
  mfaToken.value = token
  mfaDeadline.value = Date.now() + expiresIn * 1000
  now.value = Date.now()
  mfaTimer = setTimeout(() => backToKey(STAFF_CODE_EXPIRED), expiresIn * 1000)
  tickTimer = setInterval(() => { now.value = Date.now() }, 1000)
  nextTick(() => codeInput.value?.focus())
}

/** Μόνο ψηφία, έως 6 (επικόλληση «123 456» ή «123-456» γίνεται «123456»). */
function onCodeInput(event: Event): void {
  const el = event.target as HTMLInputElement
  const digits = el.value.replace(/\D/g, '').slice(0, DIGITS)
  el.value = digits
  code.value = digits
  codeError.value = null
}
const focusCode = () => codeInput.value?.focus()

// Αυτόματη υποβολή μόλις γραφτούν 6 ψηφία (ή συμπληρωθούν από το κινητό με one-time-code)
watch(code, (v) => { if (v.length === DIGITS) submitCode() })

function backToKey(notice: string | null = null): void {
  stopTimers()
  mfaToken.value = null
  code.value = ''
  codeError.value = null
  codeLocked.value = null
  keyNotice.value = notice
}

async function submitCode(): Promise<void> {
  if (!canSubmitCode.value || !mfaToken.value) return
  busy.value = true
  codeError.value = null
  try {
    const session = await import('@/admin/session')
    const res = await session.verifyCode(mfaToken.value, code.value)
    backToKey()
    session.useConsoleSession().start(res)
    router.replace({ name: 'console-alerts' })
  } catch (e) {
    if (e instanceof ApiError && e.status === 401 && e.detail === 'invalid_code') {
      codeError.value = STAFF_CODE_WRONG
      code.value = ''
      nextTick(focusCode)
    } else if (e instanceof ApiError && e.status === 401) {
      backToKey(STAFF_CODE_EXPIRED)                     // mfa_expired: λήξη, ήδη χρησιμοποιημένο ή άλλο δίκτυο
    } else if (e instanceof ApiError && e.status === 429) {
      codeLocked.value = staffCodeLocked(Math.max(1, Math.ceil((e.retryAfter ?? 900) / 60)))
      code.value = ''
    } else {
      ui.toast('Κάτι πήγε στραβά. Δοκίμασε ξανά σε λίγο.', 'error')
    }
  } finally {
    busy.value = false
  }
}

const locked = computed(() => lockedText.value !== null)
const canSubmit = computed(() => ui.online && !locked.value && key.value.trim().length > 0 && !busy.value)

function minutesText(seconds: number | null): string {
  const mins = Math.max(1, Math.ceil((seconds ?? 600) / 60))
  return mins === 1 ? 'σε ένα λεπτό' : `σε ${mins} λεπτά`
}

async function submit(): Promise<void> {
  if (!canSubmit.value) return
  busy.value = true
  error.value = null
  keyNotice.value = null
  try {
    const challenge = await auth.login(key.value)
    key.value = ''
    if (challenge) {                                  // κλειδί προσωπικού: βήμα κωδικού στην ίδια οθόνη
      startCodeStep(challenge.mfa_token, challenge.expires_in)
      return
    }
    try {
      const m = await me.load(true)
      if (m?.avatar_id) auth.markOnboarded()
    } catch { /* συνεχίζουμε· το S04 θα ξαναπροσπαθήσει */ }
    router.replace({ name: auth.onboarded ? 'today' : 'onboarding' })
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) {
      error.value = 'Αυτό το κλειδί δεν το αναγνωρίζουμε. Έλεγξε τα γράμματα και τους αριθμούς.'
    } else if (e instanceof ApiError && e.status === 429) {
      lockedText.value = `Έγιναν πολλές προσπάθειες. Δοκίμασε ξανά ${minutesText(e.retryAfter)}. Αν δεν θυμάσαι το κλειδί, ρώτα τον γονιό σου ή την ομάδα.`
      key.value = ''
      unlockTimer = setTimeout(() => { lockedText.value = null }, (e.retryAfter ?? 600) * 1000)
    } else if (e instanceof ApiError && e.status === 403) {
      /* S19 / S21: πλοήγηση από τον client */
    } else {
      ui.toast('Κάτι πήγε στραβά. Δοκίμασε ξανά σε λίγο.', 'error')
    }
  } finally {
    busy.value = false
  }
}

onBeforeUnmount(() => { if (unlockTimer) clearTimeout(unlockTimer); stopTimers() })
</script>

<template>
  <div class="screen">
    <TopBar :avatar="false" />
    <main class="screen__body body">
      <div class="hero">
        <LogoMark :height="44" wordmark :word-size="40" />
        <p class="hero__line t-body muted">Κατέγραψε τι τρως, μάθε για το φαγητό, κέρδισε κάρτες.</p>
      </div>
      <section v-if="mfaToken" class="codecard" aria-labelledby="code-title" data-test="code-panel">
        <div class="codecard__top">
          <p class="codecard__ok" role="status"><span class="codecard__okdot"><Icon name="check" :size="16" :stroke="3" /></span>{{ STAFF_CODE_KEY_OK }}</p>
          <span class="codecard__step">{{ STAFF_CODE_STEP }}</span>
        </div>
        <span class="codecard__ico" aria-hidden="true"><Icon name="shield" :size="30" /></span>
        <h2 id="code-title" class="t-display codecard__title">{{ STAFF_CODE_TITLE }}</h2>
        <p class="codecard__copy">{{ STAFF_CODE_COPY }}</p>
        <form class="form" @submit.prevent="submitCode">
          <label class="codecard__label" for="staff-code">{{ STAFF_CODE_LABEL }}</label>
          <div class="otp" :class="{ 'otp--locked': codeLocked !== null, 'otp--error': !!codeError }" @click="focusCode">
            <input id="staff-code" ref="codeInput" class="otp__input" :value="code" type="text" inputmode="numeric"
                   autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" spellcheck="false"
                   :disabled="codeLocked !== null" :aria-invalid="!!codeError || undefined"
                   :aria-describedby="codeError ? 'staff-code-error' : 'staff-code-timer'"
                   @input="onCodeInput" @focus="codeFocused = true" @blur="codeFocused = false" />
            <span v-for="i in DIGITS" :key="i" class="otp__box" aria-hidden="true" data-test="otp-box"
                  :class="{ 'otp__box--filled': i <= code.length,
                            'otp__box--active': codeFocused && (i === code.length + 1 || (code.length === DIGITS && i === DIGITS)) }">{{ code[i - 1] ?? '' }}</span>
          </div>
          <div v-if="codeError" id="staff-code-error" class="codecard__msg" role="alert"><Icon name="warning" :size="18" /><span>{{ codeError }}</span></div>
          <div v-if="codeLocked" class="codecard__msg" role="status"><Icon name="lock" :size="18" /><span>{{ codeLocked }}</span></div>
          <p v-else id="staff-code-timer" class="codecard__timer" :class="{ 'codecard__timer--low': secondsLeft <= 60 }">
            <Icon name="clock" :size="16" /><span>{{ staffCodeTimeLeft(secondsLeft) }}</span>
          </p>
          <div class="stack">
            <AppButton type="submit" :disabled="!canSubmitCode" :loading="busy">{{ STAFF_CODE_SUBMIT }}</AppButton>
            <button type="button" class="codecard__back" @click="backToKey()"><Icon name="back" :size="18" />{{ STAFF_CODE_BACK }}</button>
          </div>
        </form>
      </section>
      <div v-else class="formcard">
        <h2 class="t-display">Μπες με το κλειδί σου</h2>
        <p class="t-body muted">Το κλειδί σού το έδωσε η ερευνητική ομάδα.</p>
        <form class="form" @submit.prevent="submit">
          <div v-if="keyNotice" class="msg" role="status">{{ keyNotice }}</div>
          <AccessKeyInput v-model="key" :error="error" :locked="locked" :locked-text="lockedText ?? undefined" @update:model-value="error = null" />
          <div class="stack">
            <AppButton type="submit" :disabled="!canSubmit" :loading="busy">Μπες</AppButton>
            <AppButton variant="ghost" @click="noKeyOpen = true">Δεν έχω κλειδί</AppButton>
          </div>
        </form>
      </div>
    </main>

    <BottomSheet :open="noKeyOpen" labelled-by="nokey-title" @close="noKeyOpen = false">
      <span class="sheet-ico"><Icon name="lock" :size="26" /></span>
      <h3 id="nokey-title" class="t-title">Δεν έχεις κλειδί;</h3>
      <p class="t-body">Το κλειδί το δίνει η ερευνητική ομάδα. Ρώτα τον γονιό σου ή την ομάδα.</p>
      <AppButton @click="noKeyOpen = false">Κατάλαβα</AppButton>
    </BottomSheet>
  </div>
</template>

<style scoped>
.body { padding: 28px 20px 40px; gap: 18px; }
/* compact/medium: ίδια ροή με πριν (οι wrappers δεν αλλάζουν τη διάταξη)· η φράση του hero είναι μόνο για το desktop */
.hero, .formcard { display: contents; }
.hero__line { display: none; }
.form { display: flex; flex-direction: column; gap: 18px; margin-top: 4px; }
/* expanded: δύο μισά, αριστερά πάνελ ταυτότητας, δεξιά κάρτα φόρμας 420 px */
@media (min-width: 1024px) {
  .body { display: grid; grid-template-columns: 1fr 1fr; align-items: center; gap: 48px; padding: 32px 32px 56px; min-height: calc(100dvh - var(--header-height)); }
  .hero { display: flex; flex-direction: column; justify-content: center; gap: 20px; background: var(--color-surface); border-radius: 28px; padding: 48px 40px; min-height: 420px; }
  .hero__line { display: block; font-size: calc(18px * var(--text-scale)); max-width: 28ch; }
  .formcard { display: flex; flex-direction: column; gap: 18px; width: 100%; max-width: 420px; justify-self: center; border: 1px solid var(--color-line); border-radius: 24px; padding: 32px 28px; box-shadow: var(--shadow-card); }
  .codecard { width: 100%; max-width: 440px; justify-self: center; padding: 32px 28px 24px; }
}
.msg { display: flex; align-items: flex-start; gap: 8px; font-size: calc(15px * var(--text-scale)); line-height: 1.4; }

/* Βήμα κωδικού: ξεχωριστό πάνελ σε ναυτικό μπλε, σε κάθε πλάτος (όχι display: contents όπως η φόρμα του κλειδιού) */
.codecard { display: flex; flex-direction: column; gap: 14px; background: var(--color-navy); color: #fff;
  border-radius: 24px; padding: 24px 20px 20px; box-shadow: var(--shadow-card); animation: codecard-in .22s ease-out; }
@media (prefers-reduced-motion: reduce) { .codecard { animation: none; } }
@keyframes codecard-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
.codecard__top { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.codecard__ok { display: inline-flex; align-items: center; gap: 8px; margin: 0; font-weight: 700; font-size: calc(15px * var(--text-scale)); }
.codecard__okdot { width: 24px; height: 24px; border-radius: 50%; background: var(--color-positive); color: #fff; display: inline-flex; align-items: center; justify-content: center; }
.codecard__step { font-size: calc(13px * var(--text-scale)); font-weight: 700; letter-spacing: .04em; text-transform: uppercase;
  color: var(--color-on-navy-muted); border: 1px solid var(--color-navy-line); border-radius: var(--radius-pill); padding: 3px 10px; }
.codecard__ico { width: 56px; height: 56px; border-radius: 18px; background: var(--color-navy-2); display: flex; align-items: center; justify-content: center; margin-top: 4px; }
.codecard__title { color: #fff; margin: 0; }
.codecard__copy { margin: 0; color: var(--color-on-navy-muted); font-size: calc(16px * var(--text-scale)); line-height: 1.45; }
.codecard__label { font-weight: 700; font-size: calc(14px * var(--text-scale)); }
.otp { position: relative; display: grid; grid-template-columns: repeat(6, 1fr); gap: 8px; cursor: text; }
.otp__input { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; border: 0; font-size: 16px; cursor: text; }
.otp__box { height: 60px; border-radius: 14px; background: #fff; color: var(--color-on-primary); /* λευκό κουτί σε κάθε θέμα: σκούρα ψηφία και στο dark */ border: 2px solid transparent;
  display: flex; align-items: center; justify-content: center; font: 700 calc(28px * var(--text-scale)) / 1 var(--font-body);
  font-variant-numeric: tabular-nums; transition: border-color .12s, box-shadow .12s; }
.otp__box--active { border-color: var(--color-primary); box-shadow: 0 0 0 3px rgba(255, 90, 31, 0.35); }
.otp--error .otp__box { border-color: var(--color-help); }
.otp--locked .otp__box { background: var(--color-navy-2); border-color: var(--color-navy-line); }
.otp--locked { cursor: not-allowed; }
.codecard__msg { display: flex; align-items: flex-start; gap: 8px; margin: 0; padding: 10px 12px; border-radius: 12px;
  background: rgba(255, 255, 255, 0.1); border-left: 4px solid var(--color-help); font-size: calc(15px * var(--text-scale)); line-height: 1.4; }
.codecard__timer { display: flex; align-items: center; gap: 6px; margin: 0; color: var(--color-on-navy-muted); font-size: calc(14px * var(--text-scale)); font-variant-numeric: tabular-nums; }
.codecard__timer--low { color: var(--color-help); font-weight: 700; }
.codecard__back { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 44px; background: transparent;
  border: 0; color: #fff; font-weight: 700; text-decoration: underline; text-underline-offset: 4px; cursor: pointer; font-size: calc(16px * var(--text-scale)); }
.codecard__back:hover { color: var(--color-on-navy-muted); }
.codecard :focus-visible { outline-color: var(--color-help); }
.sheet-ico { width: 56px; height: 56px; border-radius: 18px; background: var(--color-surface); display: flex; align-items: center; justify-content: center; }
</style>
