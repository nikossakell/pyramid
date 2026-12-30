// POST /ask — Βοηθός (S13). Η απάντηση έρχεται ολόκληρη μετά την επικύρωση (χωρίς streaming)· το PWA τη δείχνει σε
// κομμάτια (parts), ένα-ένα (stores/chat.ts).
import { request } from './client'
import type { Stage } from './diagnostics'

export const QUESTION_MAX_LENGTH = 300
// Ο server μπορεί να κάνει δύο κλήσεις στο Krikri (ASK_TIMEOUT_SECONDS η καθεμία)· σε CPU αργεί.
export const ASK_TIMEOUT_MS = 300_000

// clarify (2026-12-17): ο Βοηθός δεν κατάλαβε τι ρωτά το παιδί και ζητά να το γράψει αλλιώς (με προτάσεις)
// refer_support, health, health_urgent, about (2026-12-30): σταθερά κείμενα, το μοντέλο δεν καλείται
export type AskKind = 'answer' | 'no_info' | 'clarify' | 'sensitive' | 'support' | 'error'
  | 'refer_support' | 'health' | 'health_urgent' | 'about'
export type AskSource = { title: string; organization: string; version?: string; section?: string; pages?: string }
export type Helpline = { number: string; label: string }
export type AskOut = {
  kind: AskKind
  text: string
  parts?: string[]               // answer (2026-12-17): το κείμενο σε μηνύματα συζήτησης, ' '.join(parts) == text
  sources?: AskSource[]
  helplines?: Helpline[]
  suggestions?: string[]
  help_token?: string            // μόνο σε support υψηλού κινδύνου, με ενεργά τα alerts: πλαίσιο «γράψε μας»
  diagnostics?: { stages: Stage[] } | null
}

export const askQuestion = (question: string, signal?: AbortSignal) =>
  request<AskOut>('/ask', { method: 'POST', json: { question }, signal, timeoutMs: ASK_TIMEOUT_MS })
