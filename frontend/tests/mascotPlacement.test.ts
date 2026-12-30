// @vitest-environment jsdom
// Ταπ: πού εμφανίζεται (S11, S04 κενή μέρα, S07, S20α, S19) και πού ΠΟΤΕ (κανόνας 4, docs/mascot.md).
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installDom } from './helpers/dom'

const api = vi.hoisted(() => ({ listMeals: vi.fn(), listDays: vi.fn(), getFoodGroups: vi.fn(), feedback: vi.fn(), cards: vi.fn(),
  analyzePhoto: vi.fn(), getMe: vi.fn() }))
vi.mock('@/api/meals', async (orig) => ({ ...(await orig<typeof import('@/api/meals')>()), listMeals: api.listMeals, listDays: api.listDays,
  analyzePhoto: api.analyzePhoto }))
vi.mock('@/api/foods', () => ({ getFoodGroups: api.getFoodGroups, searchFoods: vi.fn(), getFoodAbout: vi.fn() }))
vi.mock('@/api/feedback', () => ({ getFeedbackToday: api.feedback }))
vi.mock('@/api/cards', () => ({ listCards: api.cards }))
vi.mock('@/api/me', () => ({ getMe: api.getMe, updateMe: vi.fn(), sendHelpMessage: vi.fn() }))
vi.mock('@/api/diagnostics', () => ({ getDiagnostics: vi.fn() }))

import SavedView from '@/views/SavedView.vue'
import TodayView from '@/views/TodayView.vue'
import AnalysisView from '@/views/AnalysisView.vue'
import StudyEndView from '@/views/StudyEndView.vue'
import NewLogSheet from '@/components/log/NewLogSheet.vue'
import HelpSheet from '@/components/modals/HelpSheet.vue'
import { TAP_EMPTY_COPY, TAP_EMPTY_TITLE } from '@/lib/copy'
import { useLogStore } from '@/stores/log'
import { useMealsStore } from '@/stores/meals'
import { useUiStore } from '@/stores/ui'

const SRC = resolve(__dirname, '../src')
const files = (dir: string): string[] => readdirSync(dir).flatMap((f) => {
  const p = join(dir, f)
  return statSync(p).isDirectory() ? files(p) : [p]
})
const GROUPS = [
  { code: 'vegetables', label_el: 'Λαχανικά', shown: true, sort: 1 },
  { code: 'fruit', label_el: 'Φρούτα', shown: true, sort: 2 },
  { code: 'whole_grains', label_el: 'Δημητριακά ολικής άλεσης', shown: true, sort: 3 },
  { code: 'dairy', label_el: 'Γαλακτοκομικά', shown: true, sort: 4 },
  { code: 'fish', label_el: 'Ψάρι', shown: true, sort: 5 },
]

let router: Router
let w: VueWrapper | null = null
function makeRouter(): Router {
  const Stub = { template: '<div />' }
  return createRouter({ history: createMemoryHistory(), routes: [
    ...['today', 'log', 'chat', 'saved', 'camera', 'text', 'search', 'cards', 'profile', 'history', 'categories', 'privacy', 'about']
      .map((name) => ({ path: `/${name}`, name, component: Stub })),
    { path: '/categories/:code', name: 'category', component: Stub },
  ] })
}
async function view(component: object, path: string, props: Record<string, unknown> = {}): Promise<VueWrapper> {
  await router.push(path)
  w = mount(component, { props, attachTo: document.body, global: { plugins: [router] } })
  await flushPromises()
  return w
}

beforeEach(() => {
  installDom(); setActivePinia(createPinia()); router = makeRouter()
  for (const f of Object.values(api)) f.mockReset()
  api.listMeals.mockResolvedValue([]); api.listDays.mockResolvedValue([]); api.getFoodGroups.mockResolvedValue(GROUPS)
  api.feedback.mockResolvedValue({ messages: [] }); api.cards.mockResolvedValue([])
  api.getMe.mockResolvedValue({ photo_status: 'available' })
  api.analyzePhoto.mockReturnValue(new Promise(() => {}))
})
afterEach(() => { w?.unmount(); w = null; document.body.innerHTML = '' })

describe('S11 αποθηκεύτηκε', () => {
  it('save με τις διακριτές ομάδες σε σειρά καταλόγου (όχι της διεύθυνσης), το κείμενο και η λίστα μένουν', async () => {
    useMealsStore().groups = GROUPS
    const v = await view(SavedView, '/saved?slot=lunch&groups=dairy,fruit,vegetables,fish,dairy')
    const tap = v.get('[data-tap]')
    expect(tap.attributes('data-state')).toBe('save')
    expect(v.findAll('.tap-chip').map((c) => c.attributes('data-group'))).toEqual(['vegetables', 'fruit', 'dairy'])
    expect(v.text()).toContain('Καταγράφηκε!')
    expect(v.text()).toContain('Το μεσημεριανό σου είχε λαχανικά, φρούτα, γαλακτοκομικά και ψάρι.')
    expect(v.findAll('.groups li')).toHaveLength(4)
  })

  it('η πλοήγηση δεν περιμένει το animation', async () => {
    vi.useFakeTimers()
    useMealsStore().groups = GROUPS
    const v = await view(SavedView, '/saved?slot=lunch&groups=fruit')
    const end = v.findAll('button').find((b) => b.text() === 'Τέλος')!
    await end.trigger('click')
    await vi.advanceTimersByTimeAsync(0)
    expect(router.currentRoute.value.name).toBe('today')
    vi.useRealTimers()
  })
})

describe('S04 κενή μέρα', () => {
  it('ο Ταπ κοιμάται, ουδέτερο κείμενο, κουμπί καταγραφής· χωρίς ενοχές ή σερί', async () => {
    const v = await view(TodayView, '/today')
    const empty = v.get('[data-test="empty-day"]')
    expect(empty.get('[data-tap]').attributes('data-state')).toBe('empty')
    expect(empty.text()).toContain(TAP_EMPTY_TITLE)
    expect(empty.text()).toContain(TAP_EMPTY_COPY)
    expect(empty.text()).not.toMatch(/σερί|ξέχασες|πρέπει|μέρες στη σειρά/i)
    await empty.get('button').trigger('click'); await flushPromises()
    expect(router.currentRoute.value.name).toBe('log')
  })
  it('με γεύμα σήμερα: δεν υπάρχει', async () => {
    const today = useMealsStore().today
    api.listMeals.mockResolvedValue([{ id: 'm1', eaten_on: today, slot: 'lunch', items: [], food_groups: ['fruit'], source: 'manual' }])
    const v = await view(TodayView, '/today')
    expect(v.find('[data-test="empty-day"]').exists()).toBe(false)
  })
})

describe('S07, S20α, S19', () => {
  it('S07: waiting όσο περιμένει την ανάλυση', async () => {
    useLogStore().setImage(new Blob([new Uint8Array([0xff, 0xd8])], { type: 'image/jpeg' }))
    const v = await view(AnalysisView, '/camera')
    expect(v.get('[data-tap]').attributes('data-state')).toBe('waiting')
    expect(v.text()).toContain('Βλέπω τι έχει το πιάτο…')
  })
  it('S20α: εκτός σύνδεσης ο Ταπ με το ανάποδο wifi και ορατό κείμενο· με σύνδεση όχι', async () => {
    const ui = useUiStore()
    ui.online = false
    const v = await view(NewLogSheet, '/log', { open: true })
    const row = document.querySelector('.offline')!
    expect(row.querySelector('[data-tap]')!.getAttribute('data-state')).toBe('offline')
    expect(row.textContent).toContain('Είσαι εκτός σύνδεσης.')
    v.unmount(); w = null; document.body.innerHTML = ''
    ui.online = true
    await view(NewLogSheet, '/log', { open: true })
    expect(document.querySelector('[data-tap]')).toBeNull()
  })
  it('S19: ο Ταπ χαιρετά (bye)', async () => {
    const v = await view(StudyEndView, '/today')
    expect(v.get('[data-tap]').attributes('data-state')).toBe('bye')
    expect(v.text()).toContain('Οι 12 εβδομάδες τελείωσαν. Ευχαριστούμε!')
  })
})

describe('κανόνας 4: ΠΟΤΕ σε βοήθεια, κονσόλα, σφάλματα εισόδου', () => {
  // Οι μόνες οθόνες που επιτρέπεται να εισάγουν τον Ταπ.
  const ALLOWED = ['views/SavedView.vue', 'views/TodayView.vue', 'views/AnalysisView.vue', 'components/log/NewLogSheet.vue',
    'views/StudyEndView.vue', 'views/ChatView.vue',
    'components/dev/DevPanel.vue',          // εργαλείο ανάπτυξης (DEV / DIAGNOSTICS), όχι οθόνη του παιδιού
    // Fridge Fight (2026-12-23): ο Ταπ στο ταμπλό (fx atlas tap/*) και στα φύλλα νίκης / ήττας. Κρύβεται όσο είναι ανοιχτή η Βοήθεια.
    'game/art.ts', 'game/assets/atlas/fx.json', 'game/render/renderer.ts', 'views/game/BattleView.vue',
  ].sort()
  it('ο Ταπ εισάγεται μόνο από τις εγκεκριμένες οθόνες', () => {
    const users = files(SRC)
      .filter((f) => !f.includes(join('components', 'mascot')) && /import\s+TapMascot\b|from\s+['"]@\/components\/mascot\/|assets\/tap\/|tapArt\(|['"]tap\/(?:idle|ready|catch|chew|happy|dizzy)/.test(readFileSync(f, 'utf-8')))
      .map((f) => relative(SRC, f).split('\\').join('/')).sort()
    expect(users).toEqual(ALLOWED)
  })
  it.each([
    'components/modals/HelpSheet.vue', 'components/ui/TopBar.vue', 'components/game/GameManual.vue',
    'components/modals/LeaveStudyInfo.vue', 'views/LoginView.vue', 'views/ErrorView.vue', 'lib/helplines.ts',
  ])('%s: χωρίς Ταπ', (f) => {
    expect(readFileSync(join(SRC, f), 'utf-8')).not.toMatch(/TapMascot|mascot|Ταπ/)
  })
  it('η κονσόλα ερευνητών (src/admin) δεν ξέρει τον Ταπ', () => {
    for (const f of files(join(SRC, 'admin'))) expect(readFileSync(f, 'utf-8'), f).not.toMatch(/TapMascot|mascot|Ταπ/)
  })
  it('M01 HelpSheet δεν δείχνει Ταπ', async () => {
    useUiStore().helpOpen = true
    await view(HelpSheet, '/today', { open: true })
    expect(document.body.innerHTML).not.toBe('')
    expect(document.querySelector('[data-tap]')).toBeNull()
  })
})
