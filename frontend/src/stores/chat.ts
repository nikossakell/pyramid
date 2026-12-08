/**
 * Βοηθός (S13): η συνομιλία ζει ΜΟΝΟ στη μνήμη της καρτέλας (όχι localStorage, όχι server): χάνεται με ανανέωση ή
 * αποσύνδεση. Ο server δεν κρατά ούτε ερωτήσεις ούτε απαντήσεις (μόνο κλειστές τιμές στο audit).
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ApiError, OFFLINE } from '@/api/client'
import { askQuestion, type AskKind, type AskSource, type Helpline } from '@/api/ask'
import { useDiagnosticsStore } from './diagnostics'

export type ChatMessage =
  | { id: number; role: 'user'; text: string; failed?: boolean }
  | { id: number; role: 'ai'; kind: AskKind | 'greeting' | 'unavailable' | 'limit'; text: string; sources?: AskSource[]; helplines?: Helpline[] }

// [*εγκεκριμένη λίστα] C25: 2-4 chips
export const DEFAULT_SUGGESTIONS = ['Γιατί χρειάζομαι σίδηρο;', 'Τι κάνει η βιταμίνη D;', 'Γιατί να τρώω όσπρια;']
const GREETING = 'Γεια! Είμαι ο βοηθός του PYRAMID. Είμαι πρόγραμμα AI, όχι άνθρωπος. Μπορώ να σου εξηγήσω πράγματα για τα τρόφιμα. Ρώτα με ό,τι θες.'
const UNAVAILABLE = 'Ο βοηθός δεν είναι διαθέσιμος αυτή τη στιγμή. Δοκίμασε ξανά αργότερα.'
const BUSY = 'Ο βοηθός απαντά σε κάποιον άλλον. Δοκίμασε ξανά σε λίγο.'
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
      push({ role: 'ai', kind: res.kind, text: res.text, sources: res.sources, helplines: res.helplines })
      suggestions.value = res.suggestions?.length ? res.suggestions : res.kind === 'answer' ? [] : suggestions.value
    } catch (e) {
      diag.askError(e)
      if (e instanceof ApiError && e.status === 501) disabled.value = true
      else if (e instanceof ApiError && e.status === 429) push({ role: 'ai', kind: 'limit', text: LIMIT })
      else if (e instanceof ApiError && e.status === 503) {
        const busy = (e.body as { ask_busy?: boolean } | null)?.ask_busy === true
        push({ role: 'ai', kind: 'unavailable', text: busy ? BUSY : UNAVAILABLE })
      } else if (e instanceof ApiError && e.status === OFFLINE && e.detail === 'aborted') {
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

  function reset(): void {
    controller?.abort()
    messages.value = [{ id: 0, role: 'ai', kind: 'greeting', text: GREETING }]
    suggestions.value = [...DEFAULT_SUGGESTIONS]
    timedOut.value = null
    disabled.value = false
  }

  return { messages, suggestions, pending, timedOut, disabled, ask, retry, reset }
})
