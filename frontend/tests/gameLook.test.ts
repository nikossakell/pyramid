// Εμφάνιση του Fridge Fight που έχει ξαναχαλάσει (2026-12-25): πλέγμα καρτών σε μεγάλη οθόνη, κανόνες θέματος και κίνησης μέσα
// σε scoped στυλ, σακουλάκι χωρίς λογότυπο, εικονίδιο καρτέλας χωρίς φόντο.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const ROOT = resolve(__dirname, '..')
const read = (p: string): string => readFileSync(join(ROOT, p), 'utf-8')
const vue = (dir: string): string[] => readdirSync(dir).flatMap((f) => {
  const p = join(dir, f)
  return statSync(p).isDirectory() ? vue(p) : p.endsWith('.vue') ? [p] : []
})

describe('εμφάνιση', () => {
  it('μάχη σε μεγάλη οθόνη: ίσες στήλες, καμία κάρτα δεν απλώνεται σε ολόκληρη σειρά', () => {
    const css = read('src/views/game/BattleView.vue').split('@media (min-width: 760px)')[1]!
    expect(css).toMatch(/\.cards \{ display: grid; grid-template-columns: repeat\(3, minmax\(0, 1fr\)\)/)
    expect(css).toMatch(/\.cards--4 \{ grid-template-columns: repeat\(4, minmax\(0, 1fr\)\)/)
    expect(css).not.toMatch(/\.card \{[^}]*flex: 1/)
  })
  it('scoped στυλ: τίποτα μετά από :global(...), γιατί το Vue το πετάει και ο κανόνας πέφτει στο <html>', () => {
    for (const f of vue(join(ROOT, 'src'))) expect(readFileSync(f, 'utf-8'), f).not.toMatch(/:global\([^)]*\)+ +[.#\w[]/)
  })
  it('το πακέτο είναι σακουλάκι χωρίς λογότυπο ή κείμενο', () => {
    const t = read('src/components/game/PackWrapper.vue').split('<template>')[1]!.split('</template>')[0]!
    expect(t).not.toMatch(/<img|<text|title-|logo|foodArt|cardArt/)
  })
  it('εικονίδιο καρτέλας: το σήμα χωρίς φόντο, σε SVG και σε PNG με διαφάνεια', () => {
    const icons = [...read('index.html').matchAll(/<link rel="icon" href="([^"]+)"/g)].map((m) => m[1]!)
    expect(icons).toEqual(['/icons/favicon-48.png', '/favicon.svg'])
    for (const i of icons) expect(existsSync(join(ROOT, 'public', i)), i).toBe(true)
    expect(readFileSync(join(ROOT, 'public/icons/favicon-48.png'))[25]).toBe(6)     // τύπος χρώματος PNG 6: RGBA
    expect(read('public/favicon.svg')).not.toMatch(/fill="(?:white|#fff(?:fff)?)"/i)     // κανένα λευκό φόντο
  })
})
