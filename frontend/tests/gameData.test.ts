// Fridge Fight: δεδομένα, σχέδια και κανόνες προϊόντος που ελέγχονται στατικά (κανόνες 1, 2, 3, 5, 6, 8, 10).
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { CARDS, NUTRITION_TERMS, validateCards, type CardsFile } from '@/game/cards'
import { FOES } from '@/game/foes'
import { LEVELS, PER_WORLD, validateLevels, WORLDS } from '@/game/levels'
import { GAME as TEXTS } from '@/lib/copy'
import cardsRaw from '@/game/data/cards.json'
import levelsRaw from '@/game/data/levels.json'
import foodsAtlas from '@/game/assets/atlas/foods.json'
import foesAtlas from '@/game/assets/atlas/foes.json'
import fxAtlas from '@/game/assets/atlas/fx.json'
import type { LevelDef } from '@/game/types'

const SRC = resolve(__dirname, '../src')
const GAME = join(SRC, 'game')
const COPY = JSON.parse(readFileSync(resolve(__dirname, '../../docs/game/copy.el.json'), 'utf-8')) as Record<string, unknown>
const files = (dir: string): string[] => readdirSync(dir).flatMap((f) => {
  const p = join(dir, f)
  return statSync(p).isDirectory() ? files(p) : [p]
})
const strings = (x: unknown): string[] => (typeof x === 'string' ? [x] : Array.isArray(x) ? x.flatMap(strings)
  : x && typeof x === 'object' ? Object.values(x).flatMap(strings) : [])
const gameTexts = (): string[] => [
  ...CARDS.flatMap((c) => [c.name_el, c.effect_el]),
  ...FOES.flatMap((f) => [f.name_el, f.about_el, f.tip_el]),
  ...LEVELS.map((l) => l.name_el),
  ...strings(COPY),
]

/** Κανόνας 8 (2026-12-25): λέξεις βαθμίδας μόνο για την ΚΑΡΤΑ (TIER_TEXTS), ποτέ για φαγητό, εχθρό ή πίστα. Κανόνας 3: καμία κατάταξη, σύγκριση ή κοινοποίηση. Κανόνας 5: καμία ενοχή. */
const TIER_WORDS = /σπάνι|ασυνήθιστ|επικ[όήάέ]|θρυλικ|κοινή κάρτα|\brare\b|\bepic\b|\bcommon\b|\btier\b|χρυσ[ήό] κάρτα/i
const TIER_TEXTS = [...TEXTS.pack.new_card, ...TEXTS.cards.tier, ...TEXTS.cards.tiers, ...TEXTS.manual.sections.filter((s) => s.id === 'packs' || s.id === 'cards').flatMap((s) => s.items)]
const SOCIAL_WORDS = /κατάταξ|βαθμολογί|πρώτος στην|άλλα παιδιά|οι φίλοι σου|μοιράσου|κοινοποί|\bshare\b|leaderboard/i
const GUILT_WORDS = /ξέχασες|έχασες (?:μέρ|τη σειρά)|σε περιμέν|γύρνα πίσω|μην ξεχάσεις|σερί|λήγει|τελευταία ευκαιρία|μένουν \d+ (?:ώρες|λεπτά)/i
const FOOD_JUDGEMENT = /υγιειν|ανθυγιειν|κακ[όή] φαγητ|καλ[όή] φαγητ|απαγορευμέν|ένοχ|τιμωρ/i

describe('δεδομένα', () => {
  it('το docs/game/copy.el.json είναι ίδιο με το GAME (npm run game:guide το ξαναγράφει)', () => {
    expect(COPY).toEqual(JSON.parse(JSON.stringify(TEXTS)))
  })
  it('27 κάρτες, 18 εχθροί, 84 πίστες, έγκυρα (ο loader ρίχνει σφάλμα σε κακό αρχείο)', () => {
    expect(CARDS).toHaveLength(27)
    expect(FOES).toHaveLength(18)
    expect(LEVELS).toHaveLength(84)
    const bad = JSON.parse(JSON.stringify(cardsRaw)) as CardsFile
    bad.cards[1].set = 3
    expect(() => validateCards(bad)).toThrow()
    const badL = JSON.parse(JSON.stringify(levelsRaw)) as { levels: LevelDef[] }
    badL.levels[3].waves.push([1, 'no-such-foe'])
    expect(() => validateLevels(badL)).toThrow()
  })
  it('τρεις ισάξιοι κόσμοι: 28 πίστες ο καθένας, με τη σειρά, με τους δικούς τους εχθρούς και το αφεντικό στη 12η και στο τέλος', () => {
    expect(PER_WORLD).toBe(28)
    WORLDS.forEach((w, i) => {
      const own = LEVELS.slice(i * PER_WORLD, (i + 1) * PER_WORLD)
      expect(own.every((l) => l.world === w), w).toBe(true)
      expect(own.map((l) => l.name_el)).toEqual(own.map((_, k) => `${TEXTS.levels.worlds[w]} ${k + 1}`))
      const boss = FOES.find((f) => f.world === w && f.role === 'boss')!.id
      expect(own[11].waves.some(([, id]) => id === boss), `${w} 12`).toBe(true)
      expect(own[27].waves.some(([, id]) => id === boss), `${w} 28`).toBe(true)
      // Στη Μέρα και στη Νύχτα κανένας εχθρός από κόσμο που δεν έχει ανοίξει ακόμα.
      const seen = new Set(own.flatMap((l) => l.waves.map(([, id]) => FOES.find((f) => f.id === id)!.world)))
      for (const x of seen) expect(WORLDS.indexOf(x), `${w}: ${x}`).toBeLessThanOrEqual(i)
    })
    // Κάθε εχθρός εμφανίζεται κάπου.
    expect(new Set(LEVELS.flatMap((l) => l.waves.map(([, id]) => id))).size).toBe(18)
  })
  it('κάθε κάρτα έχει σχέδιο κάρτας και sprites στο atlas (idle)', () => {
    const foods = foodsAtlas.sprites as Record<string, number[]>
    for (const c of CARDS) {
      expect(existsSync(join(GAME, 'assets/cards', `${c.id}.svg`)), c.id).toBe(true)
      expect(foods[`${c.id}/idle`], c.id).toHaveLength(6)
    }
    expect(existsSync(join(GAME, 'assets/cards/back.svg'))).toBe(true)
  })
  it('κάθε εχθρός έχει περπάτημα και δάγκωμα στο atlas', () => {
    const foes = foesAtlas.sprites as Record<string, number[]>
    for (const f of FOES) {
      const pre = f.id === 'thing' ? 'thing/s1-' : `${f.id}/`
      for (const s of ['walk-1', 'walk-2', 'bite-1', 'bite-2']) expect(foes[pre + s], pre + s).toHaveLength(6)
    }
  })
  it('κάθε βλήμα και εφέ της μηχανής υπάρχει σε atlas', () => {
    const src = readFileSync(join(GAME, 'engine.ts'), 'utf-8')
    const kinds = new Set([...src.matchAll(/shot\(B, u, '([a-z-]+)'/g), ...src.matchAll(/hurt\(B, \w+, [^,()]+(?:\([^)]*\))?, '([a-z-]+)'\)/g)].map((m) => m[1]))
    const fx = fxAtlas.sprites as Record<string, number[]>
    const foods = foodsAtlas.sprites as Record<string, number[]>
    expect(kinds.size).toBeGreaterThan(8)
    for (const k of kinds) expect(fx[k] ?? foods[`${k}/idle`], k).toBeTruthy()
    for (const t of ['tap/idle', 'tap/catch', 'tap/chew-1', 'tap/chew-2', 'tap/happy', 'ice-cube']) expect(fx[t], t).toBeTruthy()
  })
  it('η γεννήτρια σχεδίων (docs/game/reference/art-source) δεν μπαίνει στην εφαρμογή', () => {
    for (const f of files(SRC)) expect(readFileSync(f, 'utf-8'), f).not.toMatch(/(?:from|import\()\s*['"][^'"]*(?:art-source|docs\/game\/reference)/)
  })
})

describe('κανόνες προϊόντος στα κείμενα του παιχνιδιού', () => {
  it('R1/R2: καμία θρεπτική τιμή, θερμίδα, βάρος, ποσοστό ή γλώσσα δίαιτας / καλού-κακού φαγητού', () => {
    for (const t of gameTexts()) {
      expect(t, t).not.toMatch(NUTRITION_TERMS)
      expect(t, t).not.toMatch(FOOD_JUDGEMENT)
    }
  })
  it('R2: οι εχθροί είναι μούχλα, μυρωδιές, έντομα, αποφάγια, πάγος — ποτέ φαγητό ή ομάδα τροφίμων', () => {
    const foodWords = /γλυκ|σοκολάτ|πατατάκ|αναψυκτικ|ζάχαρ|λίπος|τηγαν|φαστ.?φουντ|καραμέλ|κέικ|μπισκότ|πίτσ|ψωμ|κρέας|γάλα/i
    for (const f of FOES) expect(f.name_el, f.id).not.toMatch(foodWords)
  })
  it('R3, R5, R8: καμία κατάταξη ή κοινοποίηση, καμία ενοχή ή αντίστροφη μέτρηση, λέξεις βαθμίδας μόνο για κάρτες', () => {
    for (const t of gameTexts()) {
      expect(t, t).not.toMatch(SOCIAL_WORDS)
      expect(t, t).not.toMatch(GUILT_WORDS)
      if (!TIER_TEXTS.includes(t)) expect(t, t).not.toMatch(TIER_WORDS)
    }
    for (const t of TIER_TEXTS) if (TIER_WORDS.test(t) && !TEXTS.cards.tiers.includes(t)) expect(t, t).toMatch(/κάρτ/)
    expect(TIER_TEXTS.join(' ')).toMatch(/πόσο δύσκολα βγαίνει μια κάρτα\. Δεν λένε ποιο φαγητό είναι καλύτερο/)
  })
  it('R7: το αποτέλεσμα μιλά μόνο για το παιχνίδι· η μόνη πρόσκληση για καταγραφή είναι το lose_hint (2026-12-25)', () => {
    const { lose_hint: hint, ...rest } = TEXTS.end
    expect(hint).toMatch(/Κατέγραψε γεύματα, δοκίμασε κι άλλα φαγητά και έλα πάλι αύριο/)
    for (const t of strings(rest)) expect(t, t).not.toMatch(/φάε|φάγαμε|έφαγες|γεύμα|καταγραφ|πιάτο|τρως|δεν έφαγες/i)
  })
})

describe('κανόνες 6 και 10: η μάχη δεν πειράζει τις κάρτες και δε μιλά με τον server', () => {
  it('η μηχανή δεν ξέρει τη συλλογή, τα πακέτα ή το API', () => {
    for (const f of ['engine.ts', 'cards.ts', 'foes.ts', 'levels.ts', 'rng.ts', 'types.ts', 'economy.ts']) {
      const src = readFileSync(join(GAME, f), 'utf-8').replace(/\/\/.*$|\/\*[\s\S]*?\*\//gm, '')
      expect(src, f).not.toMatch(/fetch\(|XMLHttpRequest|sendBeacon|WebSocket|from '@\/api|localStorage/)
      if (f === 'engine.ts') expect(src, f).not.toMatch(/copies|\bpacks?\b|useGameStore/)
    }
  })
  it('το γεγονός νίκης δεν κουβαλά ανταμοιβή', () => {
    const src = readFileSync(join(GAME, 'types.ts'), 'utf-8')
    expect(src).toMatch(/\| \{ k: 'win' \}/)
  })
})

describe('bot: μόνο για tests και ρύθμιση', () => {
  it('κανένα αρχείο της εφαρμογής δεν εισάγει το src/game/bot.ts', () => {
    const users = files(SRC).filter((f) => !f.endsWith(join('game', 'bot.ts')) && /from\s+['"](?:\.\/bot|@\/game\/bot|\.\.\/game\/bot)['"]/.test(readFileSync(f, 'utf-8')))
    expect(users).toEqual([])
  })
  it('αν υπάρχει build, το bundle δεν περιέχει το bot', () => {
    const dist = resolve(__dirname, '../dist/assets')
    if (!existsSync(dist)) return
    for (const f of readdirSync(dist).filter((x) => x.endsWith('.js'))) expect(readFileSync(join(dist, f), 'utf-8'), f).not.toMatch(/ownedAt|multi:!0,idle:\.05/)
  })
})
