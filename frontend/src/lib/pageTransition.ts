/**
 * Μετάβαση ανάμεσα στις σελίδες (View Transitions API): το περιεχόμενο σβήνει και εμφανίζεται διακριτικά, η κεφαλίδα και η
 * πλοήγηση μένουν στη θέση τους και το πορτοκαλί pill γλιστρά στη νέα καρτέλα. Τα ονόματα και οι χρόνοι είναι στο base.css.
 * Τα ονόματα ισχύουν ΜΟΝΟ όσο υπάρχει το <html class="vt">: αλλιώς θα έφτιαχναν μόνιμα stacking contexts.
 * Χωρίς το API (παλιός browser) η νέα σελίδα απλώς εμφανίζεται με μικρό fade (html:not(.has-vt)). Με μειωμένη κίνηση: τίποτα.
 */
import { nextTick } from 'vue'
import type { RouteLocationNormalized, Router } from 'vue-router'

type Transition = { finished: Promise<void>; ready: Promise<void> }
type Doc = Document & { startViewTransition?: (update: () => Promise<void>) => Transition }

/** /today και /log είναι η ίδια οθόνη με ανοιχτό ή κλειστό φύλλο: την κίνηση την έχει το ίδιο το φύλλο. */
const SAME_SCREEN = new Set(['today', 'log'])
const SETTLE_MS = 1000

export function wantsTransition(to: RouteLocationNormalized, from: RouteLocationNormalized): boolean {
  if (!from.matched.length || to.fullPath === from.fullPath) return false
  if (to.meta.console || from.meta.console) return false
  if (SAME_SCREEN.has(String(to.name)) && SAME_SCREEN.has(String(from.name))) return false
  return document.documentElement.dataset.motion !== 'reduce'
}

export function installPageTransitions(router: Router): void {
  const doc = document as Doc
  const root = document.documentElement
  if (!doc.startViewTransition) return
  root.classList.add('has-vt')
  let settle: (() => void) | null = null
  let running = 0

  router.beforeResolve((to, from) => {
    if (!wantsTransition(to, from)) return
    return new Promise<void>((proceed) => {
      const id = ++running
      root.classList.add('vt')
      const t = doc.startViewTransition!(async () => {
        const done = new Promise<void>((r) => { settle = r; setTimeout(r, SETTLE_MS) })   // ποτέ παγωμένη οθόνη
        proceed()
        await done
        await nextTick()
        await new Promise((r) => setTimeout(r, 0))                                         // μετά το scrollBehavior
      })
      const end = (): void => { if (id === running) root.classList.remove('vt') }          // όχι αν ξεκίνησε νεότερη
      t.ready.catch(() => {})
      t.finished.then(end, end)
    })
  })
  const finish = (): void => { settle?.(); settle = null }
  router.afterEach(finish)
  router.onError(finish)
}
