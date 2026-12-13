// Μικρές διορθώσεις (item 6): χρώματα avatar από tokens, παλιές προτιμήσεις σβήνονται μία φορά.
import { createPinia, setActivePinia } from 'pinia'
import { describe, expect, it } from 'vitest'
import { installBrowser } from './helpers/browser'
import { AVATARS } from '@/components/ui/avatars'
import { useUiStore } from '@/stores/ui'

describe('avatars', () => {
  it('χρώματα μόνο από tokens (καμία σταθερή απόχρωση)', () => {
    for (const a of AVATARS) {
      expect(a.bg).toMatch(/^var\(--color-[a-z-]+\)$/)
      expect(a.fg).toMatch(/^var\(--color-[a-z-]+\)$/)
    }
  })
})

describe('ui.prefs', () => {
  it('textSize / reduceMotion σβήνονται μία φορά, το θέμα μένει', () => {
    installBrowser()
    localStorage.setItem('pyramid.prefs', JSON.stringify({ theme: 'dark', textSize: 'large', reduceMotion: true }))
    setActivePinia(createPinia())
    expect(useUiStore().prefs).toEqual({ theme: 'dark' })
    expect(JSON.parse(localStorage.getItem('pyramid.prefs')!)).toEqual({ theme: 'dark' })
  })

  it('άγνωστο θέμα → auto', () => {
    installBrowser()
    localStorage.setItem('pyramid.prefs', JSON.stringify({ theme: 'neon' }))
    setActivePinia(createPinia())
    expect(useUiStore().prefs.theme).toBe('auto')
  })
})
