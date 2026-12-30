// @vitest-environment jsdom
// Ομαλές εναλλαγές και υποσέλιδο: πότε γίνεται μετάβαση σελίδας, ότι η πλοήγηση τελειώνει πάντα (και χωρίς το API, και όταν
// ακυρώνεται), η ενότητα που ανοίγει, και ότι μενού προφίλ, υποσέλιδο και σελίδα «Το έργο» λένε το ίδιο.
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { existsSync } from 'node:fs'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'
import { installPageTransitions, wantsTransition } from '@/lib/pageTransition'
import { menuKeyOf, PARTNERS, PROFILE_MENU, SOURCES } from '@/lib/project'
import Disclosure from '@/components/ui/Disclosure.vue'
import AppFooter from '@/components/ui/AppFooter.vue'
import AboutView from '@/views/AboutView.vue'

const Page = { template: '<p>page</p>' }
const makeRouter = (): Router => createRouter({ history: createMemoryHistory(), routes: [
  { path: '/today', name: 'today', component: Page }, { path: '/log', name: 'log', component: Page },
  { path: '/history', name: 'history', component: Page }, { path: '/profile', name: 'profile', component: Page },
  { path: '/privacy', name: 'privacy', component: Page }, { path: '/about', name: 'about', component: Page },
  { path: '/console', name: 'console', component: Page, meta: { console: true } },
] })
type VtDoc = { startViewTransition?: unknown }
const root = document.documentElement

beforeEach(() => { installDom(); setActivePinia(createPinia()) })
afterEach(() => { delete (document as unknown as VtDoc).startViewTransition; root.className = ''; delete root.dataset.motion })

describe('μετάβαση σελίδας', () => {
  it('γίνεται ανάμεσα σε σελίδες, όχι στο πρώτο άνοιγμα, στο φύλλο καταγραφής, στην κονσόλα ή με μειωμένη κίνηση', async () => {
    const r = makeRouter(); await r.push('/today')
    const at = (p: string) => r.resolve(p) as never
    expect(wantsTransition(at('/history'), at('/today'))).toBe(true)
    expect(wantsTransition(at('/profile?s=settings'), at('/profile?s=appearance'))).toBe(true)
    expect(wantsTransition(at('/today'), { matched: [], fullPath: '/' } as never)).toBe(false)
    expect(wantsTransition(at('/log'), at('/today'))).toBe(false)
    expect(wantsTransition(at('/today'), at('/log'))).toBe(false)
    expect(wantsTransition(at('/console'), at('/today'))).toBe(false)
    root.dataset.motion = 'reduce'
    expect(wantsTransition(at('/history'), at('/today'))).toBe(false)
  })

  it('χωρίς το API η πλοήγηση γίνεται κανονικά', async () => {
    const r = makeRouter(); installPageTransitions(r)
    await r.push('/today'); await r.push('/history')
    expect(r.currentRoute.value.name).toBe('history')
    expect(root.classList.contains('has-vt')).toBe(false)
  })

  it('με το API: τα ονόματα ισχύουν μόνο όσο κρατά η μετάβαση', async () => {
    let during = false
    const start = vi.fn((update: () => Promise<void>) => ((during = root.classList.contains('vt')), { ready: Promise.resolve(), finished: Promise.resolve().then(update) }))
    ;(document as unknown as VtDoc).startViewTransition = start
    const r = makeRouter(); installPageTransitions(r)
    await r.push('/today')
    expect(start).not.toHaveBeenCalled()
    await r.push('/history')
    expect(during).toBe(true)
    expect(r.currentRoute.value.name).toBe('history')
    await vi.waitFor(() => expect(root.classList.contains('vt')).toBe(false))
  })
})

describe('ενότητα που ανοίγει', () => {
  it('κουμπί με aria-expanded που δείχνει στο περιεχόμενό του', async () => {
    const w = mount(Disclosure, { props: { title: 'Τα πακέτα' }, slots: { default: '<p>κείμενο</p>' } })
    const b = w.get('button')
    expect(b.attributes('aria-expanded')).toBe('false')
    expect(w.find(`[id="${b.attributes('aria-controls')}"]`).text()).toBe('κείμενο')
    await b.trigger('click'); expect(b.attributes('aria-expanded')).toBe('true')
    await b.trigger('click'); expect(b.attributes('aria-expanded')).toBe('false')
  })
})

describe('υποσέλιδο και «Το έργο»', () => {
  const mounted = async (c: object, path: string) => {
    const r = makeRouter(); await r.push(path)
    const w = mount(c, { global: { plugins: [r], stubs: { BottomNav: true, TopBar: true } } }); await flushPromises(); return w
  }
  it('το υποσέλιδο έχει τα δύο λογότυπα, την EFSA και τις σελίδες του μενού προφίλ με τη σωστή ενεργή', async () => {
    const w = await mounted(AppFooter, '/profile?s=settings')
    expect(w.findAll('img').map((i) => i.attributes('alt'))).toEqual(PARTNERS.map((p) => p.name))
    expect(w.text()).toContain('EFSA')
    // κάθε λογότυπο οδηγεί στην επίσημη σελίδα του πανεπιστημίου
    expect(w.findAll('.logos a').map((a) => a.attributes('href'))).toEqual(['https://www.auth.gr', 'https://www.uom.gr'])
    for (const a of w.findAll('a[target="_blank"]')) expect(a.attributes('rel')).toBe('noopener noreferrer')
    const links = w.findAll('nav a')
    expect(links.map((a) => a.text())).toEqual(PROFILE_MENU.map((m) => m.label))
    expect(links.filter((a) => a.attributes('aria-current') === 'page').map((a) => a.text())).toEqual(['Ρυθμίσεις'])
  })
  it('η σελίδα δείχνει κάθε συνεργάτη και κάθε πηγή, με ασφαλείς εξωτερικούς συνδέσμους', async () => {
    const w = await mounted(AboutView, '/about')
    for (const x of [...PARTNERS, ...SOURCES]) expect(w.text()).toContain(x.name)
    for (const a of w.findAll('a[target="_blank"]')) expect(a.attributes('rel')).toBe('noopener noreferrer')
  })
  it('τα λογότυπα σερβίρονται από εμάς', () => {
    for (const p of PARTNERS) expect(existsSync(`public${p.logo}`)).toBe(true)
  })
  it('menuKeyOf', () => {
    expect([menuKeyOf('about', undefined), menuKeyOf('privacy', 'x'), menuKeyOf('profile', undefined), menuKeyOf('profile', 'settings'), menuKeyOf('today', undefined)])
      .toEqual(['about', 'privacy', 'appearance', 'settings', null])
  })
})
