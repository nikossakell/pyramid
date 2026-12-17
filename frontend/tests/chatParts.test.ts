// Βοηθός σε κομμάτια (2026-12-17): μεγάλη απάντηση σε διαδοχικά μηνύματα με «πληκτρολογεί…», ειδοποίηση για κάθε
// μήνυμα, διακοπή με νέα ερώτηση και «Πες μου τα υπόλοιπα» από τη μνήμη (χωρίς νέο αίτημα).
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ ask: vi.fn(), sound: vi.fn() }))
vi.mock('@/api/ask', () => ({ askQuestion: api.ask, QUESTION_MAX_LENGTH: 300, ASK_TIMEOUT_MS: 300_000 }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))
vi.mock('@/lib/notifySound', () => ({ playNotifySound: api.sound }))

import { MORE_NOTE, MORE_SUGGESTION, typingDelay, useChatStore } from '@/stores/chat'

const SRC = [{ title: 'Iron', organization: 'EFSA' }]
const answer = (parts: string[]) => ({ kind: 'answer', text: parts.join(' '), parts, sources: SRC })
const aiTexts = () => useChatStore().messages.filter((m) => m.role === 'ai').slice(1).map((m) => m.text)

beforeEach(() => {
  setActivePinia(createPinia()); vi.useFakeTimers()
  api.ask.mockReset(); api.sound.mockReset()
})
afterEach(() => { vi.useRealTimers() })

describe('απάντηση σε κομμάτια', () => {
  it('το πρώτο αμέσως, τα επόμενα μετά από «πληκτρολογεί…»· πηγές μόνο στο τελευταίο', async () => {
    api.ask.mockResolvedValue(answer(['Α1. Α2.', 'Β1.', 'Γ1.']))
    const c = useChatStore()
    await c.ask('Τι έχουν οι φακές;')
    expect(aiTexts()).toEqual(['Α1. Α2.'])
    expect(c.typing).toBe(true)
    await vi.advanceTimersByTimeAsync(typingDelay('Β1.'))
    expect(aiTexts()).toEqual(['Α1. Α2.', 'Β1.'])
    await vi.advanceTimersByTimeAsync(typingDelay('Γ1.'))
    expect(aiTexts()).toEqual(['Α1. Α2.', 'Β1.', 'Γ1.'])
    expect(c.typing).toBe(false)
    const ai = c.messages.filter((m) => m.role === 'ai')
    expect(ai.map((m) => (m.role === 'ai' ? !!m.sources : null))).toEqual([false, false, false, true])
  })

  it('κάθε κομμάτι είναι νέα ειδοποίηση όταν το παιδί είναι σε άλλη σελίδα', async () => {
    api.ask.mockResolvedValue(answer(['Α.', 'Β.', 'Γ.']))
    const c = useChatStore()
    await c.ask('Τι έχουν οι φακές;')
    await vi.runAllTimersAsync()
    expect(c.unread).toBe(3)
    expect(api.sound).toHaveBeenCalledTimes(3)
  })

  it('ένα κομμάτι: όπως πριν, χωρίς «πληκτρολογεί…»', async () => {
    api.ask.mockResolvedValue(answer(['Μόνο ένα.']))
    const c = useChatStore()
    await c.ask('Τι είναι ο σίδηρος;')
    expect(aiTexts()).toEqual(['Μόνο ένα.'])
    expect(c.typing).toBe(false)
  })
})

describe('διακοπή με νέα ερώτηση', () => {
  it('σταματά τη ροή, απαντά στη νέα και μετά λέει ότι έχει κι άλλα· τα υπόλοιπα από τη μνήμη', async () => {
    api.ask.mockResolvedValueOnce(answer(['Φ1.', 'Φ2.', 'Φ3.'])).mockResolvedValueOnce(answer(['Ρ1.']))
    const c = useChatStore()
    c.setViewing(true)
    await c.ask('Τι έχουν οι φακές;')
    await vi.advanceTimersByTimeAsync(typingDelay('Φ2.'))
    expect(aiTexts()).toEqual(['Φ1.', 'Φ2.'])
    await c.ask('Και τα ρεβίθια;')                                   // ενώ «πληκτρολογεί» το Φ3
    await vi.runAllTimersAsync()
    expect(aiTexts()).toEqual(['Φ1.', 'Φ2.', 'Ρ1.', MORE_NOTE])        // το Φ3 δεν ήρθε
    expect(c.suggestions[0]).toBe(MORE_SUGGESTION)
    await c.ask(MORE_SUGGESTION)
    await vi.runAllTimersAsync()
    expect(aiTexts()).toEqual(['Φ1.', 'Φ2.', 'Ρ1.', MORE_NOTE, 'Φ3.'])
    expect(api.ask).toHaveBeenCalledTimes(2)                         // χωρίς τρίτο αίτημα
    expect(c.suggestions).not.toContain(MORE_SUGGESTION)
  })

  it('νέα απάντηση σε κομμάτια: το «έχω κι άλλα» έρχεται μετά το τελευταίο της', async () => {
    api.ask.mockResolvedValueOnce(answer(['Φ1.', 'Φ2.'])).mockResolvedValueOnce(answer(['Ρ1.', 'Ρ2.']))
    const c = useChatStore()
    await c.ask('Τι έχουν οι φακές;')
    await c.ask('Και τα ρεβίθια;')
    expect(aiTexts()).toEqual(['Φ1.', 'Ρ1.'])
    await vi.runAllTimersAsync()
    expect(aiTexts()).toEqual(['Φ1.', 'Ρ1.', 'Ρ2.', MORE_NOTE])
  })

  it('χωρίς διακοπή δεν υπάρχει σημείωμα· reset σταματά τα πάντα', async () => {
    api.ask.mockResolvedValue(answer(['Φ1.', 'Φ2.']))
    const c = useChatStore()
    await c.ask('Τι έχουν οι φακές;')
    await vi.runAllTimersAsync()
    expect(aiTexts()).not.toContain(MORE_NOTE)
    await c.ask('Ξανά;')
    c.reset()
    await vi.runAllTimersAsync()
    expect(c.messages).toHaveLength(1)
    expect(c.typing).toBe(false)
  })
})
