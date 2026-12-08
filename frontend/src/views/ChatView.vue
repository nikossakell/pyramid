<script setup lang="ts">
// S13 Βοηθός (συνομιλία AI, Βήμα 5.2): μία οθόνη, χωρίς streaming· στο πρώτο άνοιγμα το M08 AIDisclosure.
// C20 ChatBubble.User (με «Δεν στάλθηκε · Πάτα για ξανά») · C21 ChatBubble.AI με ετικέτα AI και πηγή (R11) ·
// C22 ChatThinking («Ψάχνω σε εγκεκριμένες πηγές…» → «Ακόμα ψάχνω…» → λήξη F9 με «Δοκίμασε ξανά») ·
// C23 ChatSafetyMessage (το μοντέλο παρακάμπτεται· ζεστό, όχι συναγερμός· η συνομιλία δεν κλειδώνει) ·
// C25 SuggestionChips. Μόνιμη γραμμή «Μιλάς με AI. Μπορεί να κάνει λάθη.» (R4). Εκτός σύνδεσης: λωρίδα, χωρίς αποστολή.
// Η συνομιλία μένει μόνο στη μνήμη (stores/chat.ts). API: POST /ask (501 με ASK_ENABLED=false → placeholder).
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import TopBar from '@/components/ui/TopBar.vue'
import BottomNav from '@/components/ui/BottomNav.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Icon from '@/components/ui/Icon.vue'
import AIDisclosure from '@/components/modals/AIDisclosure.vue'
import { QUESTION_MAX_LENGTH, type AskSource } from '@/api/ask'
import { useChatStore } from '@/stores/chat'
import { useUiStore } from '@/stores/ui'

const chat = useChatStore()
const ui = useUiStore()
const draft = ref('')
const list = ref<HTMLElement | null>(null)
const slow = ref(false)
let slowTimer: ReturnType<typeof setTimeout> | null = null

const M08_KEY = 'pyramid.ai_disclosure_seen'
const m08 = ref(false)
onMounted(() => {
  try { m08.value = localStorage.getItem(M08_KEY) !== '1' } catch { m08.value = true }
  scrollDown()
})
function ack(): void {
  m08.value = false
  try { localStorage.setItem(M08_KEY, '1') } catch { /* ignore */ }
}

const canSend = computed(() => draft.value.trim().length > 0 && !chat.pending && ui.online)

function send(text?: string): void {
  const q = (text ?? draft.value).trim()
  if (!q || chat.pending || !ui.online) return
  draft.value = ''
  chat.ask(q)
}

function sourceLine(s: AskSource): string {
  return [s.organization, `«${s.title}»`, s.section ? `ενότητα ${s.section}` : ''].filter(Boolean).join(' · ')
}

async function scrollDown(): Promise<void> {
  await nextTick()
  list.value?.scrollTo({ top: list.value.scrollHeight, behavior: 'smooth' })
}
watch(() => [chat.messages.length, chat.pending, chat.timedOut], scrollDown)
watch(() => chat.pending, (p) => {
  if (slowTimer) clearTimeout(slowTimer)
  slow.value = false
  if (p) slowTimer = setTimeout(() => { slow.value = true }, 10_000)
})
onBeforeUnmount(() => { if (slowTimer) clearTimeout(slowTimer) })
</script>

<template>
  <div class="screen">
    <TopBar title="Βοηθός" />
    <p class="ailine"><Icon name="sparkle" :size="16" :stroke="2" />Μιλάς με AI. Μπορεί να κάνει λάθη.</p>
    <p v-if="!ui.online" class="banner" role="status"><Icon name="offline" :size="18" />Ο βοηθός χρειάζεται σύνδεση. Οι καταγραφές με αναζήτηση δουλεύουν κανονικά.</p>

    <main v-if="chat.disabled" class="screen__body plain">
      <EmptyState icon="chat" text="[*Αυτή η ενότητα δεν είναι διαθέσιμη ακόμα.]" />
    </main>
    <main v-else ref="list" class="screen__body thread" aria-live="polite">
      <template v-for="m in chat.messages" :key="m.id">
        <div v-if="m.role === 'user'" class="row row--user">
          <p class="bubble bubble--user t-body">{{ m.text }}</p>
          <button v-if="m.failed" type="button" class="failed t-caption" @click="chat.retry(m.text)">
            <Icon name="refresh" :size="14" :stroke="2" />Δεν στάλθηκε · Πάτα για ξανά
          </button>
        </div>
        <div v-else class="row row--ai">
          <span class="who"><span class="ai-tag">AI</span>Βοηθός PYRAMID</span>
          <div class="bubble bubble--ai" :class="{ 'bubble--support': m.kind === 'support' }">
            <p class="t-body">{{ m.text }}</p>
            <ul v-if="m.helplines?.length" class="lines">
              <li v-for="h in m.helplines" :key="h.number">
                <a :href="`tel:${h.number}`" class="line pressable"><Icon name="phone" :size="18" :stroke="2" /><b>{{ h.number }}</b><span>{{ h.label }}</span></a>
              </li>
            </ul>
            <p v-for="(s, i) in m.sources ?? []" :key="i" class="src t-caption"><Icon name="shield" :size="14" :stroke="2" />{{ sourceLine(s) }}</p>
          </div>
        </div>
      </template>

      <div v-if="chat.pending" class="row row--ai" role="status">
        <span class="who"><span class="ai-tag">AI</span>Βοηθός PYRAMID</span>
        <p class="bubble bubble--ai thinking t-body"><span class="dots" aria-hidden="true"><i /><i /><i /></span>{{ slow ? 'Ακόμα ψάχνω, λίγο υπομονή…' : 'Ψάχνω σε εγκεκριμένες πηγές…' }}</p>
      </div>
      <div v-else-if="chat.timedOut" class="row row--ai">
        <span class="who"><span class="ai-tag">AI</span>Βοηθός PYRAMID</span>
        <div class="bubble bubble--ai">
          <p class="t-body">Ο βοηθός αργεί να απαντήσει. Δοκίμασε ξανά σε λίγο.</p>
          <button type="button" class="chip chip--outline retry" @click="chat.retry(chat.timedOut!)"><Icon name="refresh" :size="16" :stroke="2" />Δοκίμασε ξανά</button>
        </div>
      </div>
    </main>

    <footer v-if="!chat.disabled" class="composer-wrap">
      <div v-if="chat.suggestions.length && !chat.pending" class="chips" aria-label="Προτεινόμενες ερωτήσεις">
        <button v-for="s in chat.suggestions" :key="s" type="button" class="chip" :disabled="!ui.online" @click="send(s)">{{ s }}</button>
      </div>
      <form class="composer" @submit.prevent="send()">
        <label for="chat-input" class="visually-hidden">Μήνυμα</label>
        <input id="chat-input" v-model="draft" class="input" type="text" placeholder="Μήνυμα" :maxlength="QUESTION_MAX_LENGTH"
               enterkeyhint="send" autocomplete="off" :disabled="!ui.online" />
        <button type="submit" class="send pressable" :disabled="!canSend" aria-label="Αποστολή"><Icon name="chevron" :size="22" :stroke="2.6" /></button>
      </form>
    </footer>
    <BottomNav active="chat" />
    <AIDisclosure :open="m08" @close="ack" />
  </div>
</template>

<style scoped>
.ailine { margin: 0; padding: 6px 16px; display: flex; align-items: center; gap: 6px; font-size: calc(13px * var(--text-scale)); font-weight: 600;
  background: var(--color-secondary-tint); color: var(--color-text); }
.thread { gap: 14px; padding-top: 16px; }
.row { display: flex; flex-direction: column; gap: 4px; max-width: 88%; }
.row--user { align-self: flex-end; align-items: flex-end; }
.row--ai { align-self: flex-start; }
.who { display: inline-flex; align-items: center; gap: 6px; font-size: calc(12px * var(--text-scale)); font-weight: 700; color: var(--color-text-muted); }
.ai-tag { background: var(--color-secondary); color: #fff; border-radius: 6px; padding: 1px 6px; font-size: calc(11px * var(--text-scale)); font-weight: 800; }
.bubble { margin: 0; border-radius: 20px; padding: 12px 14px; display: flex; flex-direction: column; gap: 8px; overflow-wrap: anywhere; }
.bubble p { margin: 0; }
.bubble--user { background: var(--color-navy); color: #fff; border-bottom-right-radius: 6px; }
.bubble--ai { background: var(--color-surface); border-bottom-left-radius: 6px; }
.bubble--support { background: var(--color-help-surface); border: 1.5px solid var(--color-help); color: var(--color-on-primary); }
.src { display: flex; gap: 6px; align-items: flex-start; color: var(--color-text-muted); border-top: 1px solid var(--color-line); padding-top: 8px; }
.bubble--support .src { color: inherit; }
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
.composer-wrap { padding: 8px 16px 10px; display: flex; flex-direction: column; gap: 8px; background: var(--color-bg); border-top: 1px solid var(--color-line); }
.chips { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; }
.chip { white-space: nowrap; }
.composer { display: flex; gap: 8px; align-items: center; }
.input { flex: 1; min-width: 0; height: 48px; border-radius: 24px; border: 2px solid var(--color-absent); padding: 0 18px; font-size: calc(16px * var(--text-scale)); background: var(--color-bg); color: inherit; }
.input:focus { outline: none; border-color: var(--color-ink); }
.send { width: 48px; height: 48px; border-radius: 50%; border: 0; background: var(--color-primary); color: var(--color-on-primary); display: flex; align-items: center; justify-content: center; transform: rotate(0deg); }
.send:disabled { background: var(--color-surface); color: var(--color-absent); }
@media (min-width: 1024px) {
  .thread, .composer-wrap { width: 100%; max-width: 760px; margin: 0 auto; }
  .row { max-width: 75%; }
}
</style>
