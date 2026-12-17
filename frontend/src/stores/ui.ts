/**
 * UI: προτιμήσεις (S17: θέμα) σε localStorage, online/offline, toasts (C27), HelpSheet (M01). Τίποτα από αυτά δεν είναι
 * δεδομένο της μελέτης. Μέγεθος κειμένου: ένα, σταθερό. Μείωση κίνησης: δεν είναι επιλογή μέσα στην εφαρμογή· ακολουθεί τη
 * ρύθμιση της συσκευής (prefers-reduced-motion) και γράφεται στο <html data-motion> για τα στυλ.
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export type Theme = 'light' | 'dark' | 'auto'
export type Toast = { id: number; text: string; kind: 'success' | 'info' | 'error'; action?: { label: string; run: () => void } }

const PREFS_KEY = 'pyramid.prefs'
type Prefs = { theme: Theme }
const DEFAULTS: Prefs = { theme: 'auto' }

function loadPrefs(): Prefs {
  try {
    const saved = JSON.parse(localStorage.getItem(PREFS_KEY) ?? '{}') as Record<string, unknown>
    const prefs: Prefs = { theme: saved.theme === 'light' || saved.theme === 'dark' || saved.theme === 'auto' ? saved.theme : DEFAULTS.theme }
    // Παλιές τιμές (textSize, reduceMotion) σβήνονται μία φορά: ξαναγράφεται μόνο ό,τι υπάρχει πια
    if (Object.keys(saved).some((k) => k !== 'theme')) localStorage.setItem(PREFS_KEY, JSON.stringify(prefs))
    return prefs
  } catch { return { ...DEFAULTS } }
}

export const useUiStore = defineStore('ui', () => {
  const prefs = ref<Prefs>(loadPrefs())
  const online = ref(navigator.onLine)
  const toasts = ref<Toast[]>([])
  const helpOpen = ref(false)
  // Μενού προφίλ του TopBar (2026-12-17): μένει ανοιχτό όταν πας σε άλλη σελίδα ΑΠΟ το ίδιο το μενού (γρήγορη πλοήγηση·
  // κάθε σελίδα έχει δικό της TopBar, άρα η κατάσταση ζει εδώ). Κλείνει με κλικ έξω, Esc, Έξοδο ή πλοήγηση από αλλού.
  const profileMenuOpen = ref(false)
  let profileMenuKeep = false
  function keepProfileMenuOnNextRoute(): void { profileMenuKeep = true }
  /** App.vue, σε κάθε αλλαγή διαδρομής. */
  function routeChanged(): void {
    if (!profileMenuKeep) profileMenuOpen.value = false
    profileMenuKeep = false
  }
  const reconnected = ref(false)          // C28 «Συνδέθηκες ξανά.» κρύβεται αυτόματα
  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  const reduceMotion = ref(motionQuery.matches)
  let nextId = 1

  function applyPreferences(): void {
    const root = document.documentElement
    const dark = prefs.value.theme === 'dark' || (prefs.value.theme === 'auto' && window.matchMedia('(prefers-color-scheme: dark)').matches)
    root.dataset.theme = dark ? 'dark' : 'light'
    reduceMotion.value = motionQuery.matches
    root.dataset.motion = reduceMotion.value ? 'reduce' : 'full'
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#121110' : '#ffffff')
    try { localStorage.setItem(PREFS_KEY, JSON.stringify(prefs.value)) } catch { /* ignore */ }
  }

  function setPrefs(patch: Partial<Prefs>): void {
    prefs.value = { ...prefs.value, ...patch }
    applyPreferences()
  }

  function toast(text: string, kind: Toast['kind'] = 'info', action?: Toast['action']): void {
    const id = nextId++
    toasts.value.push({ id, text, kind, action })
    setTimeout(() => dismiss(id), kind === 'error' ? 8000 : 4000)
  }
  function dismiss(id: number): void {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }

  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', applyPreferences)
  motionQuery.addEventListener('change', applyPreferences)
  window.addEventListener('offline', () => { online.value = false; reconnected.value = false })
  window.addEventListener('online', () => {
    online.value = true
    reconnected.value = true
    setTimeout(() => { reconnected.value = false }, 3000)
  })

  return { prefs, reduceMotion, online, reconnected, toasts, helpOpen, profileMenuOpen, keepProfileMenuOnNextRoute, routeChanged,
    applyPreferences, setPrefs, toast, dismiss }
})
