// Βοηθός (S13): η συνομιλία μένει στη μνήμη· απάντηση, προτάσεις, 501 → placeholder, 429, 503 busy, λήξη χρόνου (F9).
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'

const ask = vi.hoisted(() => vi.fn())
vi.mock('@/api/ask', () => ({ askQuestion: ask, QUESTION_MAX_LENGTH: 300, ASK_TIMEOUT_MS: 300_000 }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import { DEFAULT_SUGGESTIONS, useChatStore } from '@/stores/chat'

describe('chat store', () => {
  beforeEach(() => { setActivePinia(createPinia()); ask.mockReset() })

  it('starts with the greeting and default suggestions', () => {
    const c = useChatStore()
    expect(c.messages).toHaveLength(1)
    expect(c.messages[0]).toMatchObject({ role: 'ai', kind: 'greeting' })
    expect(c.suggestions).toEqual(DEFAULT_SUGGESTIONS)
  })

  it('adds the question and the answer with its source', async () => {
    ask.mockResolvedValue({ kind: 'answer', text: 'Ο σίδηρος…', sources: [{ title: 'Iron', organization: 'EFSA' }] })
    const c = useChatStore()
    await c.ask('  Γιατί σίδηρο; ')
    expect(ask).toHaveBeenCalledWith('Γιατί σίδηρο;', expect.any(AbortSignal))
    expect(c.messages.slice(1)).toMatchObject([{ role: 'user', text: 'Γιατί σίδηρο;' },
      { role: 'ai', kind: 'answer', sources: [{ title: 'Iron' }] }])
    expect(c.suggestions).toEqual([])
    expect(c.pending).toBe(false)
  })

  it('keeps server suggestions after no_info', async () => {
    ask.mockResolvedValue({ kind: 'no_info', text: 'Δεν έχω…', suggestions: ['α;', 'β;'] })
    const c = useChatStore()
    await c.ask('ματς;')
    expect(c.suggestions).toEqual(['α;', 'β;'])
  })

  it('501 hides the chat, 429 and 503 answer with fixed texts', async () => {
    const c = useChatStore()
    ask.mockRejectedValueOnce(new ApiError(429, 'ask_limit'))
    await c.ask('x')
    expect(c.messages.at(-1)).toMatchObject({ role: 'ai', kind: 'limit' })
    ask.mockRejectedValueOnce(new ApiError(503, 'ask_busy', { ask_busy: true }))      // όπως το κανονικοποιεί ο client
    await c.ask('y')
    expect(c.messages.at(-1)).toMatchObject({ kind: 'unavailable', text: expect.stringContaining('άλλη ερώτηση') })
    ask.mockRejectedValueOnce(new ApiError(503, 'service_unavailable', { ask_unavailable: true }))
    await c.ask('w')
    expect(c.messages.at(-1)).toMatchObject({ kind: 'unavailable', text: expect.stringContaining('δεν είναι διαθέσιμος') })
    ask.mockRejectedValueOnce(new ApiError(501, 'error'))
    await c.ask('z')
    expect(c.disabled).toBe(true)
  })

  it('timeout offers retry; offline marks the question as not sent', async () => {
    const c = useChatStore()
    ask.mockRejectedValueOnce(new ApiError(0, 'aborted'))
    await c.ask('αργό;')
    expect(c.timedOut).toBe('αργό;')
    ask.mockRejectedValueOnce(new ApiError(0, 'offline'))
    await c.ask('χωρίς δίκτυο;')
    expect(c.messages.at(-1)).toMatchObject({ role: 'user', failed: true })
    ask.mockResolvedValueOnce({ kind: 'answer', text: 'ok' })
    c.retry('χωρίς δίκτυο;')
    await vi.waitFor(() => expect(c.pending).toBe(false))
    expect(c.messages.filter((m) => m.role === 'user' && m.text === 'χωρίς δίκτυο;')).toHaveLength(1)
  })
})
