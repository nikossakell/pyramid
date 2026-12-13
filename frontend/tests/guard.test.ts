// Φύλακας διαδρομών (router/guard.ts): δημόσιες, χωρίς token, ληγμένο token, χωρίς onboarding, συνδεδεμένος στο /login.
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import { installBrowser } from './helpers/browser'
import { authGuard } from '@/router/guard'
import { useAuthStore } from '@/stores/auth'

const route = (name: string, pub = false) => ({ name, meta: { public: pub } })
const out = { isLoggedIn: false, onboarded: false }
const inNew = { isLoggedIn: true, onboarded: false }
const inDone = { isLoggedIn: true, onboarded: true }

describe('authGuard', () => {
  it('δημόσιες οθόνες ανοίγουν χωρίς token', () => {
    for (const n of ['splash', 'study-ended', 'not-yet', 'error']) expect(authGuard(route(n, true), out)).toBe(true)
    expect(authGuard(route('login', true), out)).toBe(true)
  })
  it('χωρίς token → S02', () => {
    expect(authGuard(route('today'), out)).toEqual({ name: 'login' })
    expect(authGuard(route('onboarding'), out)).toEqual({ name: 'login' })
  })
  it('χωρίς onboarding → S03, εκτός από το ίδιο το S03', () => {
    expect(authGuard(route('history'), inNew)).toEqual({ name: 'onboarding' })
    expect(authGuard(route('onboarding'), inNew)).toBe(true)
  })
  it('συνδεδεμένος στο /login → S04 ή S03', () => {
    expect(authGuard(route('login', true), inDone)).toEqual({ name: 'today' })
    expect(authGuard(route('login', true), inNew)).toEqual({ name: 'onboarding' })
  })
  it('συνδεδεμένος με onboarding περνά παντού', () => {
    for (const n of ['today', 'camera', 'confirm', 'history', 'chat', 'profile']) expect(authGuard(route(n), inDone)).toBe(true)
  })
})

describe('ληγμένο token', () => {
  beforeEach(() => installBrowser())
  it('token με expires_at στο παρελθόν = αποσυνδεδεμένος → S02', () => {
    localStorage.setItem('pyramid.token', 't')
    localStorage.setItem('pyramid.token_expires_at', String(Date.now() - 1000))
    localStorage.setItem('pyramid.onboarded', '1')
    setActivePinia(createPinia())
    const auth = useAuthStore()
    expect(auth.isLoggedIn).toBe(false)
    expect(authGuard(route('today'), auth)).toEqual({ name: 'login' })
  })
  it('έγκυρο token από localStorage = συνδεδεμένος', () => {
    localStorage.setItem('pyramid.token', 't')
    localStorage.setItem('pyramid.token_expires_at', String(Date.now() + 60_000))
    setActivePinia(createPinia())
    expect(useAuthStore().isLoggedIn).toBe(true)
  })
})
