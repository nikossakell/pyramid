// Fridge Fight, κανόνες προϊόντος στις οθόνες (Φάσεις 3–4), στατικός έλεγχος: κάθε sprite που ζητά ο renderer υπάρχει,
// καμία κλήση δικτύου εκτός από τις επιτρεπόμενες (κανόνας 10), κανένα κίτρινο της Βοήθειας, οδηγίες σε κάθε οθόνη, λέξεις των
// κειμένων (κανόνες 1, 2, 3, 5, 8), η μηχανή φορτώνει μόνο με τη μάχη.
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { CARDS, NUTRITION_TERMS } from '@/game/cards'
import { FOES } from '@/game/foes'
import { GAME } from '@/lib/copy'
import foodsAtlas from '@/game/assets/atlas/foods.json'
import foesAtlas from '@/game/assets/atlas/foes.json'
import fxAtlas from '@/game/assets/atlas/fx.json'

const SRC = resolve(__dirname, '../src')
const read = (p: string): string => readFileSync(join(SRC, p), 'utf-8')
const files = (dir: string): string[] => readdirSync(dir).flatMap((f) => {
  const p = join(dir, f)
  return statSync(p).isDirectory() ? files(p) : [p]
})
const rel = (f: string): string => relative(SRC, f).split('\\').join('/')
const GAME_FILES = [...files(join(SRC, 'game')), ...files(join(SRC, 'views/game')), ...files(join(SRC, 'components/game')),
  join(SRC, 'stores/game.ts'), join(SRC, 'lib/gameDev.ts')].filter((f) => /\.(ts|vue)$/.test(f) && !f.endsWith('bot.ts'))
const fx = fxAtlas.sprites as Record<string, number[]>
const foods = foodsAtlas.sprites as Record<string, number[]>
const foes = foesAtlas.sprites as Record<string, number[]>
const strings = (x: unknown): string[] => (typeof x === 'string' ? [x] : x && typeof x === 'object' ? Object.values(x).flatMap(strings) : [])

describe('sprites που μπορεί να ζητήσει ο renderer', () => {
  it('κάθε εφέ του play.ts και του renderer υπάρχει στο fx atlas', () => {
    const play = read('game/play.ts')
    const rnd = read('game/render/renderer.ts')
    const keys = new Set<string>([
      ...[...play.matchAll(/fx\.(?:stamp|sprites|beam)\([^)]*?'([a-z/-]+)'/g)].map((m) => m[1]),
      ...[...play.matchAll(/: \['([a-z-]+)', '[a-z]+'\]/g)].map((m) => m[1]),
      ...[...rnd.matchAll(/(?:fx|sprites)\.(?:sprites\.)?([a-z]+)\b(?![(\w])/g)].map((m) => m[1]).filter((k) => !['img', 'scale', 'sprites', 'calm', 'pool'].includes(k)),
      ...[...rnd.matchAll(/(?:fx|sprites)(?:\.sprites)?\['([a-z/-]+)'\]/g)].map((m) => m[1]),
    ])
    expect(keys.size).toBeGreaterThan(15)
    for (const k of keys) expect(fx[k] ?? (k.includes('/idle') ? foods[k] : undefined), k).toBeTruthy()
  })
  it('κάθε κάρτα έχει idle· τα act / dmg / swell, όπου υπάρχουν, είναι στο ίδιο id', () => {
    for (const c of CARDS) expect(foods[`${c.id}/idle`], c.id).toBeTruthy()
  })
  it('κάθε εχθρός έχει walk και bite (ή στάδια s1–s3)', () => {
    for (const f of FOES) {
      const p = foes[`${f.id}/walk-1`] ? '' : 's1-'
      for (const k of ['walk-1', 'walk-2', 'bite-1', 'bite-2']) expect(foes[`${f.id}/${p}${k}`], `${f.id}/${p}${k}`).toBeTruthy()
    }
  })
  it('ο Ταπ της μάχης: όλα τα πρόσωπα', () => {
    for (const k of ['idle', 'ready', 'catch', 'chew-1', 'chew-2', 'happy', 'dizzy']) expect(fx[`tap/${k}`], k).toBeTruthy()
  })
})

describe('κανόνας 10: δίκτυο', () => {
  it('κανένα αρχείο του παιχνιδιού δεν κάνει δικό του αίτημα (fetch, XHR, beacon, socket)', () => {
    for (const f of GAME_FILES) expect(readFileSync(f, 'utf-8'), rel(f)).not.toMatch(/\bfetch\(|XMLHttpRequest|sendBeacon|WebSocket|EventSource|navigator\.share/)
  })
  it('μόνο το stores/game μιλά με τον server, και μόνο με GET /game/state, GET /cards και POST /cards/{id}/open', () => {
    const users = GAME_FILES.filter((f) => /from '@\/api\//.test(readFileSync(f, 'utf-8')))
    for (const f of users) {
      const src = readFileSync(f, 'utf-8')
      expect(src, rel(f)).not.toMatch(/from '@\/api\/(?!cards'|client')/)
      if (rel(f) !== 'stores/game.ts') expect(src, rel(f)).toMatch(/import type \{[^}]*\} from '@\/api\/cards'/)
    }
    expect(read('stores/game.ts')).toMatch(/import \{ getGameState, listCards, openCard, type Card \} from '@\/api\/cards'/)
    expect(read('api/cards.ts')).toMatch(/api\.post<Card>\(`\/cards\/\$\{encodeURIComponent\(id\)\}\/open`\)/)
  })
  it('η μηχανή, ο renderer και ο ήχος δεν ξέρουν τίποτα από API ή αποθήκευση', () => {
    for (const p of ['game/play.ts', 'game/sound.ts', 'game/render/renderer.ts', 'game/render/assets.ts', 'game/render/particles.ts'])
      expect(read(p), p).not.toMatch(/from '@\/api|from '@\/stores|localStorage\./)
  })
})

describe('οδηγίες «?» σε κάθε οθόνη, ποτέ κίτρινες (2026-12-25)', () => {
  it('κανένα --color-help ή άλλο κίτρινο: στην εφαρμογή σημαίνει γραμμές υποστήριξης', () => {
    for (const f of GAME_FILES) {
      const src = readFileSync(f, 'utf-8').replace(/\/\/.*$/gm, '')
      expect(src, rel(f)).not.toMatch(/--color-help|#ffc629|#ffd23f|#ffd700|#ffff00|\byellow\b/i)
    }
  })
  it('οι τέσσερις οθόνες έχουν το κουμπί και το ίδιο το βιβλιαράκι', () => {
    for (const p of ['views/game/DoorView.vue', 'views/game/LevelsView.vue', 'views/game/MyCardsView.vue', 'views/game/BattleView.vue']) {
      expect(read(p), p).toMatch(/<ManualButton\b/)
      expect(read(p), p).toMatch(/<GameManual \/>/)
    }
  })
  it('οι γραμμές υποστήριξης μένουν στο Προφίλ και στο μενού του', () => {
    expect(read('views/ProfileView.vue')).toMatch(/ui\.helpOpen = true/)
  })
})

describe('κείμενα του παιχνιδιού (lib/copy.ts → GAME)', () => {
  const texts = strings(GAME)
  it('κανένα θρεπτικό, θερμίδα, βάρος ή ποσοστό (κανόνας 1)', () => {
    for (const t of texts) expect(t, t).not.toMatch(NUTRITION_TERMS)
  })
  it('καμία κρίση φαγητού, κατάταξη, ή ενοχή (κανόνες 2, 3, 5)', () => {
    for (const t of texts) {
      expect(t, t).not.toMatch(/υγιειν|ανθυγιειν|κακ[όή] φαγητ|καλ[όή] φαγητ|απαγορευμέν|ένοχ|τιμωρ/i)
      expect(t, t).not.toMatch(/κατάταξ|βαθμολογί|άλλα παιδιά|οι φίλοι σου|μοιράσου|κοινοποί|\bshare\b|leaderboard/i)
      expect(t, t).not.toMatch(/ξέχασες|έχασες (?:μέρ|τη σειρά)|σε περιμέν|γύρνα πίσω|μην ξεχάσεις|σερί|λήγει|τελευταία ευκαιρία/i)
    }
  })
  it('κανένα κείμενο σε αγκύλες', () => {
    for (const t of [...texts, ...FOES.flatMap((f) => [f.name_el, f.about_el, f.tip_el]), ...CARDS.map((c) => c.effect_el)]) expect(t, t).not.toMatch(/[[\]*]/)
  })
  it('επιβράβευση, όχι τιμωρία: το άδειο πακέτο δεν αποδίδεται στο παιδί, και λέμε ρητά ότι τίποτα δεν χάνεται', () => {
    expect(GAME.pack.empty).toBe('Έλα πάλι αύριο')
    for (const t of strings(GAME.pack)) expect(t, t).not.toMatch(/δεν κατέγραψες|επειδή|φταί|έχασες|κρίμα/i)
    expect(GAME.door.howto_note).toMatch(/μένει δικό σου/)
    expect(strings(GAME.manual).some((t) => /Κανένα φαγητό δεν χαλάει/.test(t))).toBe(true)
  })
  it('οι ήττες σχολιάζουν μόνο το παιχνίδι (κανόνας 7)', () => {
    for (const t of [GAME.end.lose, GAME.end.lose_text, GAME.end.lose_boss]) expect(t).not.toMatch(/\bεσύ\b|\bσου\b|έφαγες|γεύμα|φαγητό σου/i)
  })
  it('οι οθόνες δεν δείχνουν το tier της ρίψης (server) ή κωδικό κανόνα· η βαθμίδα είναι το σταθερό set της κάρτας', () => {
    for (const f of GAME_FILES) expect(readFileSync(f, 'utf-8').replace(/GAME\.cards\.tiers?\b/g, ''), rel(f)).not.toMatch(/\.tier\b|reason_code/)
  })
})

describe('το chunk της μάχης φορτώνει μόνο στη μάχη', () => {
  it('μηχανή, play και renderer εισάγονται μόνο από τη BattleView (και από το ίδιο το src/game)', () => {
    const heavy = /from '@\/game\/(engine|play|render\/[a-z]+)'/
    for (const f of files(SRC).filter((x) => /\.(ts|vue)$/.test(x) && !x.includes(`${join('src', 'game')}`))) {
      if (rel(f) === 'views/game/BattleView.vue') continue
      expect(readFileSync(f, 'utf-8'), rel(f)).not.toMatch(heavy)
    }
  })
  it('η BattleView φορτώνει lazy από τον router· κανένα δεδομένο παιχνιδιού στο App ή στα κοινά stores', () => {
    expect(read('router/index.ts')).toMatch(/component: \(\) => import\('@\/views\/game\/BattleView\.vue'\)/)
    for (const p of ['App.vue', 'stores/game.ts', 'stores/meals.ts', 'stores/auth.ts', 'components/dev/DevPanel.vue', 'components/today/CardTeaser.vue'])
      expect(read(p), p).not.toMatch(/from '@\/game\//)
  })
})
