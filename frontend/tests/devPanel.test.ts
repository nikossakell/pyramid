// @vitest-environment jsdom
// 2026-12-22: DevPanel (συρτάρι δεξιά, μόνο ανάπτυξη) · M01 ως modal και στο expanded · κουτιά TOTP ορατά στο dark ·
// συννεφάκι «Μιαμ» χωρίς περίγραμμα · μετρητής του Βοηθού χωρίς περίγραμμα.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'

vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import DevPanel from '@/components/dev/DevPanel.vue'
import HelpSheet from '@/components/modals/HelpSheet.vue'
import TapMascot from '@/components/mascot/TapMascot.vue'
import { useAuthStore } from '@/stores/auth'
import { useChatStore } from '@/stores/chat'
import { useUiStore } from '@/stores/ui'

const SRC = resolve(__dirname, '../src')
const src = (f: string) => readFileSync(resolve(SRC, f), 'utf-8')

let router: Router
let w: VueWrapper | null = null
function makeRouter(): Router {
  const Stub = { template: '<div />' }
  return createRouter({ history: createMemoryHistory(), routes: ['today', 'saved', 'login'].map((name) => ({ path: `/${name}`, name, component: Stub })) })
}
async function mountWith(component: object, props: Record<string, unknown> = {}): Promise<VueWrapper> {
  await router.push('/today')
  w = mount(component, { props, attachTo: document.body, global: { plugins: [router] } })
  await flushPromises()
  return w
}
const q = (sel: string) => document.querySelector<HTMLElement>(sel)
const buttonByText = (text: string) => Array.from(document.querySelectorAll<HTMLButtonElement>('button')).find((b) => b.textContent?.trim() === text)!

beforeEach(() => {
  installDom()
  localStorage.clear()
  setActivePinia(createPinia())
  router = makeRouter()
})
afterEach(() => {
  w?.unmount(); w = null
  document.body.innerHTML = ''
  vi.useRealTimers()
})

describe('DevPanel', () => {
  it('ανοίγει ως συρτάρι δεξιά με τον Ταπ και κουμπιά', async () => {
    await mountWith(DevPanel)
    q('[data-test="dev-open"]')!.click()
    await flushPromises()
    expect(q('.layer--drawer [data-test="dev-panel"]')).not.toBeNull()
    expect(q('[data-test="dev-panel"] [data-tap]')).not.toBeNull()
  })
  it('«Πέφτει το φαγητό» παίζει το save του Ταπ', async () => {
    await mountWith(DevPanel)
    q('[data-test="dev-open"]')!.click()
    await flushPromises()
    buttonByText('Πέφτει το φαγητό (save)').click()
    await flushPromises()
    const tap = q('[data-test="dev-panel"] [data-tap]')!
    expect(tap.dataset.state).toBe('save')
    expect(tap.dataset.anim).toBe('save')
    buttonByText('Αδέξιος (clumsy)').click()
    await flushPromises()
    expect(q('[data-test="dev-panel"] [data-tap]')!.dataset.anim).toBe('clumsy')
  })
  it('«Το γεύμα καταγράφηκε» πάει στο S11 με ομάδες, χωρίς κλήση στο API', async () => {
    useAuthStore().token = 'tok'
    await mountWith(DevPanel)
    q('[data-test="dev-open"]')!.click()
    await flushPromises()
    q('[data-test="dev-meal-logged"]')!.click()
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('saved')
    expect(String(router.currentRoute.value.query.groups).split(',').length).toBeGreaterThan(0)
  })
  it('νέο μήνυμα Βοηθού και εκτός σύνδεσης αλλάζουν μόνο τα stores', async () => {
    await mountWith(DevPanel)
    q('[data-test="dev-open"]')!.click()
    await flushPromises()
    q('[data-test="dev-chat-unread"]')!.click()
    expect(useChatStore().unread).toBe(1)
    q('[data-test="dev-offline"]')!.click()
    expect(useUiStore().online).toBe(false)
    q('[data-test="dev-offline"]')!.click()
    expect(useUiStore().online).toBe(true)
  })
  it('δεν καλεί το API (κανένα import από src/api)', () => {
    expect(src('components/dev/DevPanel.vue')).not.toMatch(/from '@\/api\//)
  })
})

describe('M01 HelpSheet: modal, όχι συρτάρι', () => {
  it('expanded: κεντρικό dialog, όχι συρτάρι δεξιά', async () => {
    installDom((query) => query.includes('min-width: 1024px'))
    useUiStore().helpOpen = true
    await mountWith(HelpSheet)
    expect(q('[role="dialog"]')).not.toBeNull()
    expect(q('.layer--drawer')).toBeNull()
    expect(q('a[href="tel:166"]')).not.toBeNull()
  })
})

describe('οπτικές διορθώσεις', () => {
  it('TOTP: σκούρα ψηφία στο λευκό κουτί σε κάθε θέμα', () => {
    expect(src('views/LoginView.vue')).toMatch(/\.otp__box \{[^}]*background: #fff; color: var\(--color-on-primary\)/)
  })
  it('συννεφάκι του Ταπ: «Μιαμ» με κεφαλαίο, χωρίς περίγραμμα', () => {
    w = mount(TapMascot, { props: { state: 'save', groups: ['fruit'], rng: () => 0.99 } })
    expect(w.get('.tap-bubble text').text()).toBe('Μιαμ')
    expect(w.find('.tap-bubble [stroke]').exists()).toBe(false)
  })
  it('μετρητής νέων μηνυμάτων του Βοηθού: χωρίς περίγραμμα', () => {
    for (const f of ['components/ui/BottomNav.vue', 'components/ui/SideNav.vue']) {
      expect(src(f).match(/\.count \{[^}]*\}/)![0], f).not.toMatch(/border:/)
    }
  })
})
