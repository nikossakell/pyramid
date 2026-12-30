// @vitest-environment jsdom
// S13 Βοηθός: ο Ταπ είναι το πρόσωπο του AI (σήμα + όνομα), οι δηλώσεις AI μένουν, τα μηνύματα ασφαλείας ΧΩΡΙΣ Ταπ.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'

const api = vi.hoisted(() => ({ ask: vi.fn(), sound: vi.fn(), help: vi.fn() }))
vi.mock('@/api/me', async (orig) => ({ ...(await orig<typeof import('@/api/me')>()), sendHelpMessage: api.help }))
vi.mock('@/api/ask', () => ({ askQuestion: api.ask, QUESTION_MAX_LENGTH: 300, ASK_TIMEOUT_MS: 300_000 }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))
vi.mock('@/lib/notifySound', () => ({ playNotifySound: api.sound }))

import { ApiError } from '@/api/client'
import ChatView from '@/views/ChatView.vue'
import { HELPLINES } from '@/lib/helplines'
import { HELP_EXPIRED, HELP_LIMIT, HELP_SENT, TAP_AI_DISCLAIMER, TAP_AI_GREETING, TAP_AI_LABEL, TAP_AI_PLACEHOLDER, TAP_AI_SOURCES_SHOW, TAP_AI_THINKING } from '@/lib/copy'
import { useChatStore } from '@/stores/chat'

const SRC = resolve(__dirname, '../src')
const read = (p: string) => readFileSync(resolve(SRC, p), 'utf-8')

function lum(hex: string): number {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4))
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
}
const contrast = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05) }

let w: VueWrapper | null = null
async function chat(): Promise<VueWrapper> {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/chat', name: 'chat', component: ChatView },
    ...['today', 'log', 'cards', 'profile', 'history', 'categories'].map((name) => ({ path: `/${name}`, name, component: { template: '<div/>' } }))] })
  await router.push('/chat')
  localStorage.setItem('pyramid.ai_disclosure_seen', '1')
  w = mount(ChatView, { attachTo: document.body, global: { plugins: [router] } })
  await flushPromises()
  return w
}
const rows = () => w!.findAll('.row--ai')
async function ask(q: string, out: Record<string, unknown>): Promise<void> {
  api.ask.mockResolvedValueOnce({ suggestions: [], ...out })
  useChatStore().ask(q)
  await flushPromises()
}

beforeEach(() => { installDom(); setActivePinia(createPinia()); api.ask.mockReset(); localStorage.clear() })
afterEach(() => { w?.unmount(); w = null; document.body.innerHTML = '' })

describe('S13: ο Ταπ ως πρόσωπο του AI', () => {
  it('χαιρετισμός (στατικός): σήμα 44 px, «[AI] Ταπ · βοηθός PYRAMID», δηλώνει ότι είναι πρόγραμμα AI', async () => {
    await chat()
    const g = rows()[0]
    expect(g.attributes('data-kind')).toBe('greeting')
    const tap = g.get('[data-tap]')
    expect(tap.classes()).toContain('tap--mark')
    expect(tap.attributes('style')).toContain('width: 44px')
    expect(g.get('.who').text()).toBe(`AI${TAP_AI_LABEL}`)
    expect(g.get('.ai-tag').text()).toBe('AI')
    expect(g.get('.bubble').text()).toBe(TAP_AI_GREETING)
    expect(TAP_AI_GREETING).toMatch(/πρόγραμμα AI, όχι άνθρωπος/)
  })

  it('μπάρα «Μιλάς με AI» με νέο κείμενο και αντίθεση ≥ 4.5:1 σε φωτεινό ΚΑΙ σκοτεινό θέμα', async () => {
    const v = await chat()
    expect(v.get('[data-test="ai-line"]').text()).toBe(TAP_AI_DISCLAIMER)
    const view = read('views/ChatView.vue')
    expect(view).toMatch(/\.ailine \{[^}]*background: var\(--color-ai-bar\); color: var\(--color-on-ai-bar\);/)
    const tokens = read('styles/tokens.css')
    const bg = tokens.match(/--color-ai-bar: (#[0-9a-f]{6})/i)![1], fg = tokens.match(/--color-on-ai-bar: (#[0-9a-f]{6})/i)![1]
    expect(contrast(fg, bg)).toBeGreaterThanOrEqual(4.5)
    const dark = tokens.split(":root[data-theme='dark']")[1].split('}')[0]
    expect(dark).not.toMatch(/--color-(on-)?ai-bar/)                    // ίδια τιμή και στα δύο θέματα
  })

  it('πεδίο: «Ρώτα τον Ταπ…»', async () => {
    const v = await chat()
    expect(v.get('#chat-input').attributes('placeholder')).toBe(TAP_AI_PLACEHOLDER)
  })

  it('σκέψη: σήμα σε waiting + «Ψάχνω στις πηγές, λίγη υπομονή…»', async () => {
    const v = await chat()
    api.ask.mockReturnValueOnce(new Promise(() => {}))
    useChatStore().ask('Τι κάνει η βιταμίνη C;')
    await flushPromises()
    const t = v.get('[data-test="thinking"]')
    expect(t.get('[data-tap]').attributes('data-state')).toBe('waiting')
    expect(t.text()).toContain(TAP_AI_THINKING)
    expect(t.text()).toContain(TAP_AI_LABEL)
  })

  it('απάντηση: σήμα + όνομα· το κείμενο του μοντέλου όπως ήρθε, η ερώτηση στέλνεται όπως γράφτηκε', async () => {
    await chat()
    await ask('Γιατί να τρώω όσπρια;', { kind: 'answer', text: 'Τα όσπρια έχουν φυτικές ίνες.', sources: [] })
    expect(api.ask).toHaveBeenCalledWith('Γιατί να τρώω όσπρια;', expect.anything())
    const a = rows().at(-1)!
    expect(a.attributes('data-kind')).toBe('answer')
    expect(a.find('[data-tap]').exists()).toBe(true)
    expect(a.get('.bubble').text()).toBe('Τα όσπρια έχουν φυτικές ίνες.')
  })

  it.each(['support', 'sensitive', 'refer_support', 'health', 'health_urgent'])('μήνυμα %s: ΧΩΡΙΣ σήμα, χωρίς το όνομα Ταπ, χωρίς animation· η ετικέτα AI μένει', async (kind) => {
    const v = await chat()
    await ask('…', { kind, text: '[εγκεκριμένο κείμενο υποστήριξης]', helplines: kind === 'support' ? HELPLINES : undefined })
    const s = rows().at(-1)!
    expect(s.attributes('data-kind')).toBe(kind)
    expect(s.find('[data-tap]').exists()).toBe(false)
    expect(s.text()).not.toContain('Ταπ')
    expect(s.classes()).not.toContain('row--tap')
    expect(s.get('.ai-tag').text()).toBe('AI')
    expect(s.get('.who').text()).toBe('AIΒοηθός PYRAMID')
    expect(s.find('[class*="tap"]').exists()).toBe(false)
    expect(v.findAll('[data-tap]')).toHaveLength(1)                     // μόνο ο χαιρετισμός
  })

  it('ο Ταπ δεν μπαίνει στο prompt: ούτε backend ούτε api/ask.ts ξέρουν το όνομα', () => {
    expect(read('api/ask.ts')).not.toMatch(/Ταπ|Tap/)
    expect(read('stores/chat.ts')).not.toMatch(/askQuestion\([^)]*Ταπ/)
  })
})

describe('S13: πηγές πίσω από κουμπί «i» (2026-12-22)', () => {
  const SOURCES = [{ title: 'Dietary Reference Values for iron', organization: 'EFSA', section: '3.1' }, { title: 'Iron', organization: 'WHO' }]

  it('κλειστές αρχικά· το «i» ανοίγει και κλείνει τις πηγές ΜΟΝΟ εκείνου του μηνύματος', async () => {
    await chat()
    await ask('Γιατί χρειάζομαι σίδηρο;', { kind: 'answer', text: 'Ο σίδηρος…', sources: SOURCES })
    await ask('Και η βιταμίνη C;', { kind: 'answer', text: 'Η βιταμίνη C…', sources: [SOURCES[1]] })
    const [first, second] = rows().slice(-2)
    expect(w!.findAll('[data-test="sources"]')).toHaveLength(0)
    expect(first.text()).not.toContain('EFSA')
    const btn = first.get('[data-test="sources-toggle"]')
    expect(btn.attributes('aria-expanded')).toBe('false')
    expect(btn.attributes('aria-label')).toBe(TAP_AI_SOURCES_SHOW)
    await btn.trigger('click')
    const list = first.get('[data-test="sources"]')
    expect(btn.attributes('aria-expanded')).toBe('true')
    expect(btn.attributes('aria-controls')).toBe(list.attributes('id'))
    expect(list.findAll('.src').map((s) => s.text())).toEqual(['EFSA · «Dietary Reference Values for iron» · ενότητα 3.1', 'WHO · «Iron»'])
    expect(second.find('[data-test="sources"]').exists()).toBe(false)
    await btn.trigger('click')
    expect(first.find('[data-test="sources"]').exists()).toBe(false)
  })

  it('χωρίς πηγές: χωρίς κουμπί «i»', async () => {
    await chat()
    await ask('Γεια', { kind: 'answer', text: 'Γεια σου!', sources: [] })
    expect(rows().at(-1)!.find('[data-test="sources-toggle"]').exists()).toBe(false)
    expect(rows()[0].find('[data-test="sources-toggle"]').exists()).toBe(false)     // χαιρετισμός
  })
})

describe('μήνυμα προς την ομάδα: το παιδί ξέρει αν στάλθηκε', () => {
  it.each([
    ['στάλθηκε', null, HELP_SENT, true],
    ['έληξε', new ApiError(410, 'expired'), HELP_EXPIRED, false],
    ['όριο ημέρας', new ApiError(429, 'help_limit'), HELP_LIMIT, false],
  ] as const)('%s: σωστό κείμενο, ✓ μόνο αν στάλθηκε', async (_, error, text, sent) => {
    const v = await chat()
    await ask('x', { kind: 'support', text: 'Μίλησε με κάποιον.', helplines: HELPLINES, help_token: 't' })
    if (error) api.help.mockRejectedValueOnce(error)
    else api.help.mockResolvedValueOnce(undefined)
    await v.get('[data-test="help-input"]').setValue('βοήθεια')
    await v.get('[data-test="help-form"]').trigger('submit')
    await flushPromises()
    const done = v.get('[data-test="help-done"]')
    expect(done.text()).toBe(text)
    expect(done.classes('help__done--sent')).toBe(sent)
  })
  it('λήξη και όριο: λένε ότι δεν στάλθηκε· η λήξη δεν παρουσιάζει το τηλέφωνο ως τρόπο να γράψει', () => {
    for (const t of [HELP_EXPIRED, HELP_LIMIT]) expect(t).toMatch(/μήνυμα δεν στάλθηκε/)
    expect(HELP_EXPIRED).not.toMatch(/γράψ/)
  })
})
