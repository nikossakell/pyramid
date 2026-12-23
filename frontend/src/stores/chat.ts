/**
 * Βοηθός (S13): η συνομιλία ζει ΜΟΝΟ στη μνήμη της καρτέλας (όχι localStorage, όχι server): χάνεται με ανανέωση,
 * αποσύνδεση ή είσοδο άλλου παιδιού (stores/auth.ts, forgetChild). Ο server δεν κρατά ούτε ερωτήσεις ούτε απαντήσεις
 * (μόνο κλειστές τιμές στο audit). Εξαίρεση, μόνο αν το στείλει το ίδιο το παιδί: το μήνυμα προς την ομάδα (sendHelp),
 * που ανοίγει μόνο σε μήνυμα υποστήριξης με help_token (Απόφαση 2026-12-14).
 * Ειδοποίηση (2026-12-17): απάντηση που φτάνει ενώ το παιδί είναι σε άλλη σελίδα (viewing=false) μετρά στο `unread`
 * (bubble στο «Βοηθός» του SideNav / BottomNav) και παίζει έναν σύντομο ήχο. Το άνοιγμα του Βοηθού το μηδενίζει.
 * Συζήτηση σε κομμάτια (2026-12-17): μια μεγάλη απάντηση (parts του /ask) φτάνει σε διαδοχικά μηνύματα, με
 * «πληκτρολογεί…» (typing) ανάμεσα· κάθε μήνυμα μετρά ως νέα ειδοποίηση. Αν το παιδί ρωτήσει κάτι άλλο όσο ο Βοηθός
 * «πληκτρολογεί», η ροή σταματά, απαντά στη νέα ερώτηση και μετά λέει ότι έχει κι άλλα για την προηγούμενη: το chip
 * MORE_SUGGESTION δείχνει τα υπόλοιπα (από τη μνήμη, χωρίς νέο αίτημα). Κρατιούνται μόνο τα υπόλοιπα της τελευταίας
 * διακοπής.
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ApiError, OFFLINE } from '@/api/client'
import { askQuestion, type AskKind, type AskSource, type Helpline } from '@/api/ask'
import { sendHelpMessage } from '@/api/me'
import { useDiagnosticsStore } from './diagnostics'
import { ASK_UNAVAILABLE_COPY, TAP_AI_GREETING } from '@/lib/copy'
import { isServiceUnavailable, serviceMessage } from '@/lib/serviceMessages'
import { playNotifySound } from '@/lib/notifySound'

export type HelpState = 'open' | 'sending' | 'sent' | 'failed' | 'limit' | 'expired'
export type ChatMessage =
  | { id: number; role: 'user'; text: string; failed?: boolean }
  | { id: number; role: 'ai'; kind: AskKind | 'greeting' | 'unavailable' | 'limit' | 'more'; text: string; sources?: AskSource[]; helplines?: readonly Helpline[]
      helpToken?: string; help?: HelpState }

// [*εγκεκριμένη λίστα] C25: 2-4 chips
export const DEFAULT_SUGGESTIONS = ['Γιατί χρειάζομαι σίδηρο;', 'Τι κάνει η βιταμίνη D;', 'Γιατί να τρώω όσπρια;']
// Στατικό κείμενο (όχι του LLM): ο Ταπ συστήνεται ως πρόγραμμα AI (docs/mascot.md). Το prompt του μοντέλου δεν αλλάζει.
const GREETING = TAP_AI_GREETING
const LIMIT = 'Έκανες πολλές ερωτήσεις σήμερα! Τα λέμε αύριο.'
// [*προς έγκριση]
export const MORE_NOTE = 'Αν θες, έχω κι άλλα να σου πω για την προηγούμενη ερώτησή σου, που δεν πρόλαβα.'
export const MORE_SUGGESTION = 'Πες μου τα υπόλοιπα'

/** Πόσο «πληκτρολογεί» πριν από το επόμενο κομμάτι: ανάλογα με το μήκος, 1,2–4 s. */
export function typingDelay(text: string): number {
  return Math.min(4000, Math.max(1200, 500 + text.length * 18))
}

type Delivery = { parts: string[]; sources?: AskSource[] }

export const useChatStore = defineStore('chat', () => {
  const messages = ref<ChatMessage[]>([{ id: 0, role: 'ai', kind: 'greeting', text: GREETING }])
  const suggestions = ref<string[]>([...DEFAULT_SUGGESTIONS])
  const pending = ref(false)
  const timedOut = ref<string | null>(null)       // η ερώτηση που άργησε (C22 «Δοκίμασε ξανά»)
  const disabled = ref(false)                      // 501: ο Βοηθός είναι απενεργοποιημένος στον server
  const viewing = ref(false)                       // η οθόνη του Βοηθού είναι ανοιχτή (ChatView)
  const unread = ref(0)                            // απαντήσεις που ήρθαν όσο το παιδί ήταν σε άλλη σελίδα
  const typing = ref(false)                        // ο Βοηθός «πληκτρολογεί» το επόμενο κομμάτι
  let nextId = 1
  let controller: AbortController | null = null
  let queue: Delivery | null = null                // κομμάτια που δεν έχουν φανεί ακόμα
  let timer: ReturnType<typeof setTimeout> | null = null
  let deferred: Delivery | null = null             // ό,τι δεν πρόλαβε να πει πριν από τη διακοπή
  let noteAfterDelivery = false                    // μετά την τρέχουσα απάντηση: «έχω κι άλλα…»

  type NewMessage = ChatMessage extends infer M ? (M extends ChatMessage ? Omit<M, 'id'> : never) : never
  function push(m: NewMessage): void {
    messages.value.push({ ...m, id: nextId++ } as ChatMessage)
    if (m.role === 'ai' && !viewing.value) {
      unread.value++
      playNotifySound()
    }
  }
  function setViewing(on: boolean): void {
    viewing.value = on
    if (on) unread.value = 0
  }

  function stopTimer(): void {
    if (timer) clearTimeout(timer)
    timer = null
    typing.value = false
  }
  /** Μετά το τελευταίο κομμάτι μιας απάντησης: αν υπάρχουν υπόλοιπα από διακοπή, το λέει και δίνει το chip. */
  function finishDelivery(): void {
    if (!noteAfterDelivery || !deferred) return
    noteAfterDelivery = false
    push({ role: 'ai', kind: 'more', text: MORE_NOTE })
    suggestions.value = [MORE_SUGGESTION, ...suggestions.value.filter((s) => s !== MORE_SUGGESTION)].slice(0, 4)
  }
  function deliverNext(): void {
    timer = null
    const d = queue
    if (!d || !d.parts.length) { queue = null; typing.value = false; finishDelivery(); return }
    const [text, ...rest] = d.parts
    push({ role: 'ai', kind: 'answer', text, ...(rest.length ? {} : { sources: d.sources }) })   // πηγές στο τελευταίο
    if (!rest.length) { queue = null; typing.value = false; finishDelivery(); return }
    queue = { parts: rest, sources: d.sources }
    typing.value = true
    timer = setTimeout(deliverNext, typingDelay(rest[0]))
  }
  /** Ξεκινά την παράδοση κομματιών (το πρώτο αμέσως). */
  function deliver(d: Delivery): void {
    stopTimer()
    queue = { parts: d.parts.filter((p) => p.trim()), sources: d.sources }
    deliverNext()
  }
  /** Νέα ερώτηση ενώ «πληκτρολογεί»: τα υπόλοιπα κρατιούνται για «Πες μου τα υπόλοιπα». */
  function interrupt(): void {
    if (!queue?.parts.length) return
    deferred = queue
    queue = null
    noteAfterDelivery = true
    stopTimer()
  }

  async function ask(raw: string): Promise<void> {
    const question = raw.trim()
    if (!question || pending.value) return
    // «Πες μου τα υπόλοιπα»: από τη μνήμη, χωρίς αίτημα στον server
    if (question === MORE_SUGGESTION && deferred) {
      interrupt()                                   // αν «πληκτρολογούσε» κάτι άλλο, κρατιέται αυτό τώρα
      const d = deferred
      deferred = null
      noteAfterDelivery = false
      suggestions.value = suggestions.value.filter((s) => s !== MORE_SUGGESTION)
      push({ role: 'user', text: question })
      deliver(d)
      return
    }
    interrupt()
    timedOut.value = null
    push({ role: 'user', text: question })
    pending.value = true
    controller = new AbortController()
    const diag = useDiagnosticsStore()
    try {
      const res = await askQuestion(question, controller.signal)
      diag.ask(res.diagnostics?.stages)
      suggestions.value = res.suggestions?.length ? res.suggestions : res.kind === 'answer' ? [] : suggestions.value
      if (res.kind === 'answer' && (res.parts?.length ?? 0) > 1) deliver({ parts: res.parts!, sources: res.sources })
      else {
        push({ role: 'ai', kind: res.kind, text: res.text, sources: res.sources, helplines: res.helplines,
          ...(res.kind === 'support' && res.help_token ? { helpToken: res.help_token, help: 'open' as const } : {}) })
        finishDelivery()
      }
    } catch (e) {
      diag.askError(e)
      if (e instanceof ApiError && e.status === 501) disabled.value = true
      else if (e instanceof ApiError && e.status === 429) { push({ role: 'ai', kind: 'limit', text: LIMIT }); finishDelivery() }
      else if (isServiceUnavailable(e)) { push({ role: 'ai', kind: 'unavailable', text: serviceMessage(e.detail, ASK_UNAVAILABLE_COPY) }); finishDelivery() }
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
    stopTimer()
    queue = null
    deferred = null
    noteAfterDelivery = false
    messages.value = [{ id: 0, role: 'ai', kind: 'greeting', text: GREETING }]
    suggestions.value = [...DEFAULT_SUGGESTIONS]
    timedOut.value = null
    disabled.value = false
    unread.value = 0
  }

  return { messages, suggestions, pending, timedOut, disabled, viewing, unread, typing, setViewing, ask, retry, sendHelp, reset }
})
