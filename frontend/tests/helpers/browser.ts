// Ελάχιστο «browser» για tests σε Node: localStorage στη μνήμη, navigator.onLine, window με events και matchMedia.
// Χωρίς jsdom: τα stores χρειάζονται μόνο αυτά.
import { vi } from 'vitest'

export class MemoryStorage implements Storage {
  private m = new Map<string, string>()
  get length(): number { return this.m.size }
  clear(): void { this.m.clear() }
  getItem(k: string): string | null { return this.m.has(k) ? (this.m.get(k) as string) : null }
  key(i: number): string | null { return [...this.m.keys()][i] ?? null }
  removeItem(k: string): void { this.m.delete(k) }
  setItem(k: string, v: string): void { this.m.set(k, String(v)) }
}

export type FakeBrowser = { storage: MemoryStorage; setOnline: (on: boolean) => void; fire: (type: string) => void }

/** Εγκαθιστά localStorage, navigator, window, document (μόνο ό,τι αγγίζουν τα stores). */
export function installBrowser(): FakeBrowser {
  const storage = new MemoryStorage()
  const listeners = new Map<string, Set<() => void>>()
  const nav = { onLine: true }
  const media = () => ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} })
  vi.stubGlobal('localStorage', storage)
  vi.stubGlobal('navigator', nav)
  vi.stubGlobal('window', {
    location: { origin: 'http://localhost' },
    matchMedia: media,
    addEventListener: (t: string, f: () => void) => { if (!listeners.has(t)) listeners.set(t, new Set()); listeners.get(t)!.add(f) },
    removeEventListener: (t: string, f: () => void) => { listeners.get(t)?.delete(f) },
  })
  vi.stubGlobal('document', { documentElement: { dataset: {} }, querySelector: () => null, title: '' })
  return {
    storage,
    setOnline: (on) => { nav.onLine = on },
    fire: (t) => { for (const f of listeners.get(t) ?? []) f() },
  }
}
