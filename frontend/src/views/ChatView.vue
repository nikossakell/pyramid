<script setup lang="ts">
// S13 Βοηθός (συνομιλία AI, Βήμα 5.2): μία οθόνη, χωρίς streaming· στο πρώτο άνοιγμα το M08 AIDisclosure.
// C20 ChatBubble.User (με «Δεν στάλθηκε · Πάτα για ξανά») · C21 ChatBubble.AI με ετικέτα AI και πηγή (R11: από 2026-12-22
// πίσω από μικρό κουμπί «i» στο κάτω μέρος του μηνύματος, που ανοίγει / κλείνει τις πηγές εκείνου του μηνύματος) ·
// C22 ChatThinking («Ψάχνω σε εγκεκριμένες πηγές…» → «Ακόμα ψάχνω…» → λήξη F9 με «Δοκίμασε ξανά») ·
// C23 ChatSafetyMessage (το μοντέλο παρακάμπτεται· ζεστό, όχι συναγερμός· η συνομιλία δεν κλειδώνει) ·
// C25 SuggestionChips. Μόνιμη γραμμή «Μιλάς με AI. Μπορεί να κάνει λάθη.» (R4). Εκτός σύνδεσης: λωρίδα, χωρίς αποστολή.
// Η συνομιλία μένει μόνο στη μνήμη (stores/chat.ts). API: POST /ask (501 με ASK_ENABLED=false → placeholder).
// Μήνυμα υποστήριξης με help_token (μόνο υψηλός κίνδυνος, με ενεργά alerts): πλαίσιο «γράψε μας εδώ» προς την ομάδα
// (POST /me/help-message, μία φορά). Κάθε νέο μήνυμα: ομαλή κύλιση στο τέλος (χωρίς κίνηση με «μειωμένη κίνηση»).
// Η TopBar και το BottomNav μένουν στη θέση τους (sticky)· η φόρμα αποστολής κολλά πάνω από το BottomNav.
// Άνοιγμα (2026-12-17): πάντα στο τελευταίο μήνυμα (ο router δεν κυλά στην αρχή για αυτή την οθόνη)· μηδενίζει το bubble
// μη αναγνωσμένων. ?ask=<ερώτηση> (από το S11 «Θέλεις να μάθεις κάτι για αυτό το γεύμα;»): στέλνεται αμέσως, μία φορά.
// Ταπ (2026-12-17, docs/mascot.md): το πρόσωπο του AI, μόνο εικόνα (σήμα 44 px) και όνομα «Ταπ · βοηθός PYRAMID». Η ετικέτα
// AI και η μπάρα «Μιλάς με AI» μένουν (R4). Το κείμενο του LLM, το prompt, το RAG και ο έλεγχος δεν αλλάζουν. Μηνύματα
// ασφαλείας / υποστήριξης (NO_TAP_KINDS): ΧΩΡΙΣ τον Ταπ, ούτε εικόνα ούτε όνομα (showsTap).
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Icon from '@/components/ui/Icon.vue'
import AIDisclosure from '@/components/modals/AIDisclosure.vue'
import TapMascot from '@/components/mascot/TapMascot.vue'
import { showsTap } from '@/components/mascot/tapStates'
import { QUESTION_MAX_LENGTH, type AskSource } from '@/api/ask'
import { MORE_SUGGESTION, useChatStore, type HelpState } from '@/stores/chat'
import { HELP_EXPIRED, HELP_FAILED, HELP_LABEL, HELP_LEAD, HELP_LIMIT, HELP_MAX_LENGTH, HELP_NOTE, HELP_SEND, HELP_SENDING,
  HELP_SENT, TAP_AI_DISCLAIMER, TAP_AI_LABEL, TAP_AI_PLACEHOLDER, TAP_AI_SOURCES_HIDE, TAP_AI_SOURCES_SHOW, TAP_AI_SOURCES_TITLE,
  TAP_AI_THINKING } from '@/lib/copy'
import { useUiStore } from '@/stores/ui'

/** Ζεστό πλαίσιο υποστήριξης, με τις γραμμές βοήθειας από κάτω. */
const SUPPORT_KINDS: readonly string[] = ['support', 'refer_support', 'health_urgent']
const chat = useChatStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()
const draft = ref('')
const list = ref<HTMLElement | null>(null)
const slow = ref(false)
let slowTimer: ReturnType<typeof setTimeout> | null = null

const M08_KEY = 'pyramid.ai_disclosure_seen'
const m08 = ref(false)
onMounted(() => {
  chat.setViewing(true)
  try { m08.value = localStorage.getItem(M08_KEY) !== '1' } catch { m08.value = true }
  const preset = typeof route.query.ask === 'string' ? route.query.ask.trim().slice(0, QUESTION_MAX_LENGTH) : ''
  if (preset) {
    router.replace({ name: 'chat' })                       // δεν ξαναστέλνεται με ανανέωση ή «πίσω»
    if (ui.online && !chat.pending) send(preset)
    else draft.value = preset                              // εκτός σύνδεσης: μένει στο πεδίο, για αργότερα
  }
  scrollDown(true)
  requestAnimationFrame(() => scrollDown(true))            // μετά το πρώτο layout (γραμματοσειρές, M08)
})
function ack(): void {
  m08.value = false
  try { localStorage.setItem(M08_KEY, '1') } catch { /* ignore */ }
}

const canSend = computed(() => draft.value.trim().length > 0 && !chat.pending && ui.online)

function send(text?: string): void {
  const q = (text ?? draft.value).trim()
  if (!q || chat.pending || (!ui.online && q !== MORE_SUGGESTION)) return     // τα υπόλοιπα είναι ήδη στη μνήμη
  draft.value = ''
  chat.ask(q)
}

function sourceLine(s: AskSource): string {
  return [s.organization, `«${s.title}»`, s.section ? `ενότητα ${s.section}` : ''].filter(Boolean).join(' · ')
}
/** Ποιων μηνυμάτων οι πηγές είναι ανοιχτές (κλειστές αρχικά). */
const sourcesOpen = reactive<Record<number, boolean>>({})
function toggleSources(id: number): void { sourcesOpen[id] = !sourcesOpen[id] }

const helpDrafts = reactive<Record<number, string>>({})
const HELP_DONE: Partial<Record<HelpState, string>> = { sent: HELP_SENT, limit: HELP_LIMIT, expired: HELP_EXPIRED }
async function sendHelp(id: number): Promise<void> {
  await chat.sendHelp(id, helpDrafts[id] ?? '')
  const m = chat.messages.find((x) => x.id === id)
  if (m?.role === 'ai' && m.help !== 'failed') delete helpDrafts[id]       // το κείμενο δεν μένει ούτε στη μνήμη
}

function reducedMotion(): boolean {
  return document.documentElement.dataset.motion === 'reduce' || !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
}
/** Στο τέλος της συζήτησης: η σελίδα κυλά (TopBar και φόρμα μένουν στη θέση τους)· αν το σώμα έχει δική του κύλιση, κι αυτό. */
async function scrollDown(instant = false): Promise<void> {
  await nextTick()
  const behavior: ScrollBehavior = instant || reducedMotion() ? 'auto' : 'smooth'
  const el = list.value
  if (el && el.scrollHeight > el.clientHeight + 1 && typeof el.scrollTo === 'function') el.scrollTo({ top: el.scrollHeight, behavior })
  try { window.scrollTo({ top: document.documentElement.scrollHeight, behavior }) } catch { /* jsdom */ }
}
watch(() => [chat.messages.length, chat.pending, chat.timedOut, chat.typing], () => scrollDown())
watch(() => chat.pending, (p) => {
  if (slowTimer) clearTimeout(slowTimer)
  slow.value = false
  if (p) slowTimer = setTimeout(() => { slow.value = true }, 10_000)
})
onBeforeUnmount(() => { if (slowTimer) clearTimeout(slowTimer); chat.setViewing(false) })
</script>

<template>
  <div class="screen">
    <TopBar title="Βοηθός" />
    <p class="ailine" data-test="ai-line"><Icon name="sparkle" :size="16" :stroke="2" />{{ TAP_AI_DISCLAIMER }}</p>
    <p v-if="!ui.online" class="banner" role="status"><Icon name="offline" :size="18" />Ο βοηθός χρειάζεται σύνδεση. Οι καταγραφές με αναζήτηση δουλεύουν κανονικά.</p>

    <main v-if="chat.disabled" class="screen__body plain">
      <EmptyState icon="chat" text="Αυτή η ενότητα δεν είναι διαθέσιμη ακόμα." />
    </main>
    <main v-else ref="list" class="screen__body thread" aria-live="polite">
      <template v-for="m in chat.messages" :key="m.id">
        <div v-if="m.role === 'user'" class="row row--user">
          <p class="bubble bubble--user t-body">{{ m.text }}</p>
          <button v-if="m.failed" type="button" class="failed t-caption" @click="chat.retry(m.text)">
            <Icon name="refresh" :size="14" :stroke="2" />Δεν στάλθηκε · Πάτα για ξανά
          </button>
        </div>
        <div v-else class="row row--ai" :class="{ 'row--tap': showsTap(m.kind) }" :data-kind="m.kind">
          <TapMascot v-if="showsTap(m.kind)" class="avatar" variant="mark" :size="44" />
          <div class="col">
          <span class="who"><span class="ai-tag">AI</span>{{ showsTap(m.kind) ? TAP_AI_LABEL : 'Βοηθός PYRAMID' }}</span>
          <div class="bubble bubble--ai" :class="{ 'bubble--support': SUPPORT_KINDS.includes(m.kind) }">
            <p class="t-body">{{ m.text }}</p>
            <ul v-if="m.helplines?.length" class="lines">
              <li v-for="h in m.helplines" :key="h.number">
                <a :href="`tel:${h.number}`" class="line pressable"><Icon name="phone" :size="18" :stroke="2" /><b>{{ h.number }}</b><span>{{ h.label }}</span></a>
              </li>
            </ul>
            <form v-if="m.help === 'open' || m.help === 'sending' || m.help === 'failed'" class="help" data-test="help-form"
                  @submit.prevent="sendHelp(m.id)">
              <p class="help__lead">{{ HELP_LEAD }}</p>
              <label :for="`help-${m.id}`" class="visually-hidden">{{ HELP_LABEL }}</label>
              <textarea :id="`help-${m.id}`" v-model="helpDrafts[m.id]" class="help__input" rows="3" :maxlength="HELP_MAX_LENGTH"
                        :disabled="m.help === 'sending' || !ui.online" data-test="help-input" />
              <p class="help__note t-caption"><Icon name="shield" :size="14" :stroke="2" />{{ HELP_NOTE }}</p>
              <p v-if="m.help === 'failed'" class="help__msg t-caption" role="alert">{{ HELP_FAILED }}</p>
              <button type="submit" class="help__send pressable" data-test="help-send"
                      :disabled="!(helpDrafts[m.id] ?? '').trim() || m.help === 'sending' || !ui.online">
                {{ m.help === 'sending' ? HELP_SENDING : HELP_SEND }}
              </button>
            </form>
            <p v-else-if="m.help && HELP_DONE[m.help]" class="help__done" :class="{ 'help__done--sent': m.help === 'sent' }" role="status" data-test="help-done">
              <!-- ✓ μόνο αν στάλθηκε στ’ αλήθεια -->
              <Icon :name="m.help === 'sent' ? 'check' : 'info'" :size="18" :stroke="2.4" />{{ HELP_DONE[m.help] }}
            </p>
            <template v-if="m.sources?.length">
              <div v-if="sourcesOpen[m.id]" :id="`src-${m.id}`" class="srcs" data-test="sources">
                <span class="srcs__title t-caption">{{ TAP_AI_SOURCES_TITLE }}</span>
                <p v-for="(s, i) in m.sources" :key="i" class="src t-caption"><Icon name="shield" :size="14" :stroke="2" />{{ sourceLine(s) }}</p>
              </div>
              <button type="button" class="srcbtn pressable" :class="{ 'srcbtn--on': sourcesOpen[m.id] }" data-test="sources-toggle"
                      :aria-expanded="!!sourcesOpen[m.id]" :aria-controls="`src-${m.id}`"
                      :aria-label="sourcesOpen[m.id] ? TAP_AI_SOURCES_HIDE : TAP_AI_SOURCES_SHOW"
                      :title="sourcesOpen[m.id] ? TAP_AI_SOURCES_HIDE : TAP_AI_SOURCES_SHOW" @click="toggleSources(m.id)">
                <Icon name="info" :size="18" :stroke="2.2" />
              </button>
            </template>
          </div>
          </div>
        </div>
      </template>

      <div v-if="chat.pending" class="row row--ai row--tap" role="status" data-test="thinking">
        <TapMascot class="avatar" variant="mark" state="waiting" :size="44" />
        <div class="col">
          <span class="who"><span class="ai-tag">AI</span>{{ TAP_AI_LABEL }}</span>
          <p class="bubble bubble--ai thinking t-body">{{ slow ? 'Ακόμα ψάχνω, λίγη υπομονή…' : TAP_AI_THINKING }}</p>
        </div>
      </div>
      <!-- συζήτηση σε κομμάτια: ο Βοηθός «πληκτρολογεί» το επόμενο μήνυμα· το παιδί μπορεί να γράψει και να το διακόψει -->
      <div v-else-if="chat.typing" class="row row--ai row--tap" role="status" data-test="typing">
        <TapMascot class="avatar" variant="mark" :size="44" />
        <div class="col">
          <span class="who"><span class="ai-tag">AI</span>{{ TAP_AI_LABEL }}</span>
          <p class="bubble bubble--ai thinking t-body"><span class="dots" aria-hidden="true"><i /><i /><i /></span><span class="visually-hidden">Ο βοηθός γράφει…</span></p>
        </div>
      </div>
      <div v-else-if="chat.timedOut" class="row row--ai row--tap">
        <TapMascot class="avatar" variant="mark" :size="44" />
        <div class="col">
          <span class="who"><span class="ai-tag">AI</span>{{ TAP_AI_LABEL }}</span>
          <div class="bubble bubble--ai">
            <p class="t-body">Ο βοηθός αργεί να απαντήσει. Δοκίμασε ξανά σε λίγο.</p>
            <button type="button" class="chip chip--outline retry" @click="chat.retry(chat.timedOut!)"><Icon name="refresh" :size="16" :stroke="2" />Δοκίμασε ξανά</button>
          </div>
        </div>
      </div>
    </main>

    <footer v-if="!chat.disabled" class="composer-wrap">
      <div v-if="chat.suggestions.length && !chat.pending" class="chips" aria-label="Προτεινόμενες ερωτήσεις">
        <button v-for="s in chat.suggestions" :key="s" type="button" class="chip" :class="{ 'chip--more': s === MORE_SUGGESTION }"
                :disabled="!ui.online && s !== MORE_SUGGESTION" @click="send(s)">{{ s }}</button>
      </div>
      <form class="composer" @submit.prevent="send()">
        <label for="chat-input" class="visually-hidden">Μήνυμα</label>
        <input id="chat-input" v-model="draft" class="input" type="text" :placeholder="TAP_AI_PLACEHOLDER" :maxlength="QUESTION_MAX_LENGTH"
               enterkeyhint="send" autocomplete="off" :disabled="!ui.online" />
        <button type="submit" class="send pressable" :disabled="!canSend" aria-label="Αποστολή"><Icon name="chevron" :size="22" :stroke="2.6" /></button>
      </form>
    </footer>
    <BottomNav active="chat" />
    <AIDisclosure :open="m08" @close="ack" />
  </div>
</template>

<style scoped>
/* R4: η γραμμή «Μιλάς με AI» μένει πάντα ορατή, κολλημένη κάτω από την TopBar (56 px + safe area· 72 px στο expanded) */
.ailine { position: sticky; top: calc(56px + var(--safe-top)); z-index: 15; margin: 0; padding: 6px 16px; display: flex; align-items: center; gap: 6px;
  font-size: calc(13px * var(--text-scale)); font-weight: 600; background: var(--color-ai-bar); color: var(--color-on-ai-bar); }
.thread { gap: 14px; padding-top: 16px; }
.row { display: flex; flex-direction: column; gap: 4px; max-width: 88%; }
.row--user { align-self: flex-end; align-items: flex-end; }
.row--ai { align-self: flex-start; }
.col { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
/* Ταπ: σήμα 44 px αριστερά, ετικέτα και μήνυμα δεξιά (μόνο σε μηνύματα που δεν είναι ασφαλείας) */
.row--tap { flex-direction: row; align-items: flex-start; gap: 8px; }
.avatar { margin-top: 2px; }
.who { display: inline-flex; align-items: center; gap: 6px; font-size: calc(12px * var(--text-scale)); font-weight: 700; color: var(--color-text-muted); }
.ai-tag { background: var(--color-secondary); color: #fff; border-radius: 6px; padding: 1px 6px; font-size: calc(11px * var(--text-scale)); font-weight: 800; }
.bubble { margin: 0; border-radius: 20px; padding: 12px 14px; display: flex; flex-direction: column; gap: 8px; overflow-wrap: anywhere; }
.bubble p { margin: 0; }
.bubble--user { background: var(--color-navy); color: #fff; border-bottom-right-radius: 6px; }
.bubble--ai { background: var(--color-surface); border-bottom-left-radius: 6px; }
.bubble--support { background: var(--color-help-surface); color: var(--color-on-primary); }
/* Πηγές: κλειστές αρχικά· μικρό κουμπί «i» κάτω δεξιά (ορατό 28 px, περιοχή αφής 44 px), ανοίγει τη λίστα από πάνω του */
.bubble--ai:has(.srcbtn) { padding-bottom: 6px; }
.srcs { display: flex; flex-direction: column; gap: 6px; border-top: 1px solid var(--color-line); padding-top: 8px; }
.srcs__title { font-weight: 700; color: var(--color-text-muted); }
.src { display: flex; gap: 6px; align-items: flex-start; color: var(--color-text-muted); }
.src :deep(svg) { flex: none; margin-top: 2px; }
.bubble--support .src, .bubble--support .srcs__title { color: inherit; }
.srcbtn { position: relative; align-self: flex-end; width: 28px; height: 28px; margin: -4px -6px 0 0; padding: 0; border: 0; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center; background: transparent; color: var(--color-text-muted); }
.srcbtn::before { content: ''; position: absolute; inset: -8px; }
.srcbtn:hover, .srcbtn--on { background: var(--color-line); color: inherit; }
.srcbtn:focus-visible { outline: 2px solid var(--color-secondary); outline-offset: 2px; }
.lines { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.line { display: grid; grid-template-columns: 20px auto 1fr; gap: 8px; align-items: center; min-height: 44px; padding: 6px 10px; border-radius: 14px;
  background: #fff; color: var(--color-on-primary); text-decoration: none; font-size: calc(14px * var(--text-scale)); }
.line b { font-size: calc(17px * var(--text-scale)); }
.failed { display: inline-flex; align-items: center; gap: 4px; border: 0; background: none; color: var(--color-text-muted); padding: 2px 4px; }
.thinking { flex-direction: row; align-items: center; gap: 10px; color: var(--color-text-muted); }
.dots { display: inline-flex; gap: 4px; }
.dots i { width: 6px; height: 6px; border-radius: 50%; background: var(--color-secondary); animation: blink 1.2s infinite ease-in-out; }
.dots i:nth-child(2) { animation-delay: .2s; } .dots i:nth-child(3) { animation-delay: .4s; }
@keyframes blink { 0%, 80%, 100% { opacity: .25; } 40% { opacity: 1; } }
:root[data-motion='reduce'] .dots i { animation: none; opacity: .6; }
.retry { align-self: flex-start; }
.chip--more { border-color: var(--color-secondary); font-weight: 800; }
/* Μήνυμα προς την ομάδα: λευκή κάρτα μέσα στο κίτρινο μήνυμα υποστήριξης· το κουμπί σε όλο το πλάτος (δεν αλλάζει πλάτος
   όταν γράφει «Στέλνεται…») */
.help { display: flex; flex-direction: column; gap: 8px; margin-top: 4px; padding: 12px; border-radius: 16px; background: #fff; color: var(--color-on-primary); }
.help__lead { font-weight: 700; font-size: calc(15px * var(--text-scale)); line-height: 1.45; }
.help__input { width: 100%; min-height: 88px; resize: vertical; border-radius: 12px; border: 2px solid var(--color-absent); padding: 10px 12px;
  font-size: calc(16px * var(--text-scale)); line-height: 1.45; background: #fff; color: var(--color-on-primary); }
.help__input:focus { outline: none; border-color: var(--color-navy); box-shadow: 0 0 0 3px rgba(255, 90, 31, 0.35); }
.help__note { display: flex; gap: 6px; align-items: flex-start; color: #4f5770; }
.help__msg { border: 1.5px solid var(--color-help); background: var(--color-help-surface); padding: 8px 10px; border-radius: 8px; }
.help__send { width: 100%; min-height: 48px; border: 0; border-radius: 14px; background: var(--color-navy); color: #fff; font-weight: 800; font-size: calc(16px * var(--text-scale)); }
.help__send:disabled { background: #d9dde6; color: #4f5770; }
.help__done { display: flex; gap: 8px; align-items: flex-start; margin-top: 4px; padding: 10px 12px; border-radius: 14px; background: #fff; color: var(--color-on-primary); font-weight: 600; }
.help__done :deep(svg) { flex: none; margin-top: 2px; }
.help__done--sent :deep(svg) { color: var(--color-positive); }
/* Η φόρμα κολλά στο κάτω μέρος, πάνω από το BottomNav (που είναι κι αυτό sticky) */
.composer-wrap { position: sticky; bottom: calc(84px + var(--safe-bottom)); z-index: 5; padding: 8px 16px 10px; display: flex; flex-direction: column; gap: 8px;
  background: var(--color-bg); border-top: 1px solid var(--color-line); }
.chips { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; }
.chip { white-space: nowrap; }
.composer { display: flex; gap: 8px; align-items: center; }
.input { flex: 1; min-width: 0; height: 48px; border-radius: 24px; border: 2px solid var(--color-absent); padding: 0 18px; font-size: calc(16px * var(--text-scale)); background: var(--color-bg); color: inherit; }
.input:focus { outline: none; border-color: var(--color-ink); }
.send { width: 48px; height: 48px; border-radius: 50%; border: 0; background: var(--color-primary); color: var(--color-on-primary); display: flex; align-items: center; justify-content: center; transform: rotate(0deg); }
.send:disabled { background: var(--color-surface); color: var(--color-absent); }
@media (min-width: 1024px) {
  .ailine { top: var(--header-height); }
  .composer-wrap { bottom: 0; }
  .thread, .composer-wrap { width: 100%; max-width: 760px; margin: 0 auto; }
  .row { max-width: 75%; }
}
</style>
