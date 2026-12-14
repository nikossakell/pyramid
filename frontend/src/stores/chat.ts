/**
 * Βοηθός (S13): η συνομιλία ζει ΜΟΝΟ στη μνήμη της καρτέλας (όχι localStorage, όχι server): χάνεται με ανανέωση,
 * αποσύνδεση ή είσοδο άλλου παιδιού (stores/auth.ts, forgetChild). Ο server δεν κρατά ούτε ερωτήσεις ούτε απαντήσεις
 * (μόνο κλειστές τιμές στο audit). Εξαίρεση, μόνο αν το στείλει το ίδιο το παιδί: το μήνυμα προς την ομάδα (sendHelp),
 * που ανοίγει μόνο σε μήνυμα υποστήριξης με help_token (Απόφαση 2026-12-14).
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ApiError, OFFLINE } from '@/api/client'
import { askQuestion, type AskKind, type AskSource, type Helpline } from '@/api/ask'
import { sendHelpMessage } from '@/api/me'
import { useDiagnosticsStore } from './diagnostics'
import { ASK_UNAVAILABLE_COPY } from '@/lib/copy'
import { isServiceUnavailable, serviceMessage } from '@/lib/serviceMessages'

export type HelpState = 'open' | 'sending' | 'sent' | 'failed' | 'limit' | 'expired'
export type ChatMessage =
  | { id: number; role: 'user'; text: string; failed?: boolean }
  | { id: number; role: 'ai'; kind: AskKind | 'greeting' | 'unavailable' | 'limit'; text: string; sources?: AskSource[]; helplines?: Helpline[]
      helpToken?: string; help?: HelpState }

// [*εγκεκριμένη λίστα] C25: 2-4 chips
export const DEFAULT_SUGGESTIONS = ['Γιατί χρειάζομαι σίδηρο;', 'Τι κάνει η βιταμίνη D;', 'Γιατί να τρώω όσπρια;']
const GREETING = 'Γεια! Είμαι ο βοηθός του PYRAMID. Είμαι πρόγραμμα AI, όχι άνθρωπος. Μπορώ να σου εξηγήσω πράγματα για τα τρόφιμα. Ρώτα με ό,τι θες.'
const LIMIT = 'Έκανες πολλές ερωτήσεις σήμερα! Τα λέμε αύριο.'

export const useChatStore = defineStore('chat', () => {
  const messages = ref<ChatMessage[]>([{ id: 0, role: 'ai', kind: 'greeting', text: GREETING }])
  const suggestions = ref<string[]>([...DEFAULT_SUGGESTIONS])
  const pending = ref(false)
  const timedOut = ref<string | null>(null)       // η ερώτηση που άργησε (C22 «Δοκίμασε ξανά»)
  const disabled = ref(false)                      // 501: ο Βοηθός είναι απενεργοποιημένος στον server
  let nextId = 1
  let controller: AbortController | null = null

  type NewMessage = ChatMessage extends infer M ? (M extends ChatMessage ? Omit<M, 'id'> : never) : never
  function push(m: NewMessage): void {
    messages.value.push({ ...m, id: nextId++ } as ChatMessage)
  }

  async function ask(raw: string): Promise<void> {
    const question = raw.trim()
    if (!question || pending.value) return
    timedOut.value = null
    push({ role: 'user', text: question })
    pending.value = true
    controller = new AbortController()
    const diag = useDiagnosticsStore()
    try {
      const res = await askQuestion(question, controller.signal)
      diag.ask(res.diagnostics?.stages)
      push({ role: 'ai', kind: res.kind, text: res.text, sources: res.sources, helplines: res.helplines,
        ...(res.kind === 'support' && res.help_token ? { helpToken: res.help_token, help: 'open' as const } : {}) })
      suggestions.value = res.suggestions?.length ? res.suggestions : res.kind === 'answer' ? [] : suggestions.value
    } catch (e) {
      diag.askError(e)
      if (e instanceof ApiError && e.status === 501) disabled.value = true
      else if (e instanceof ApiError && e.status === 429) push({ role: 'ai', kind: 'limit', text: LIMIT })
      else if (isServiceUnavailable(e)) push({ role: 'ai', kind: 'unavailable', text: serviceMessage(e.detail, ASK_UNAVAILABLE_COPY) })
      else if (e instanceof ApiError && e.status === OFFLINE && e.detail === 'aborted') {
        timedOut.value = question                                           // λήξη χρόνου (F9)
      } else {
        const last = messages.value[messages.value.length - 1]
        if (last?.role === 'user') last.failed = true                        // «Δεν στάλθηκε · Πάτα για ξανά»
      }
    } finally {
      pending.value = false
      controller = null
    }
  }

  function retry(question: string): void {
    messages.value = messages.value.filter((m) => !(m.role === 'user' && m.failed && m.text === question))
    timedOut.value = null
    ask(question)
  }

  /** Μήνυμα του παιδιού προς την ομάδα (μία φορά ανά μήνυμα υποστήριξης). */
  async function sendHelp(messageId: number, raw: string): Promise<void> {
    const m = messages.value.find((x) => x.id === messageId)
    const text = raw.trim()
    if (!m || m.role !== 'ai' || !m.helpToken || !text || m.help === 'sending' || m.help === 'sent') return
    m.help = 'sending'
    try {
      await sendHelpMessage(m.helpToken, text)
      m.help = 'sent'
    } catch (e) {
      const status = e instanceof ApiError ? e.status : 0
      m.help = status === 409 ? 'sent' : status === 429 ? 'limit' : status === 410 || status === 404 ? 'expired' : 'failed'
    }
    if (m.help !== 'failed') m.helpToken = undefined           // δεν ξαναστέλνεται· το token φεύγει από τη μνήμη
  }

  function reset(): void {
    controller?.abort()
    messages.value = [{ id: 0, role: 'ai', kind: 'greeting', text: GREETING }]
    suggestions.value = [...DEFAULT_SUGGESTIONS]
    timedOut.value = null
    disabled.value = false
  }

  return { messages, suggestions, pending, timedOut, disabled, ask, retry, sendHelp, reset }
})
