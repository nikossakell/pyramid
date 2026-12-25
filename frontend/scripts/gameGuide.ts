// Οδηγός του Fridge Fight σε PDF: docs/game/Fridge_Fight_odigos.pdf (npm run game:guide).
//
// Όλοι οι αριθμοί, οι κάρτες, οι εχθροί και οι πίστες διαβάζονται από τα δεδομένα του παιχνιδιού και από την προσομοίωση
// των πακέτων (docs/game/tuning/packs.json). Μετά από αλλαγή: venv/bin/python scripts/simulate_packs.py και ξανά αυτό.
// Οι εικόνες οθόνης είναι στο docs/game/guide/. Τυπώνει με Chromium: CHROME_BIN, αλλιώς ό,τι βρει στο PATH ή στο cache
// του Playwright. Καμία νέα εξάρτηση, κανένα εξωτερικό αίτημα: γραμματοσειρές και σχέδια μπαίνουν μέσα στο HTML.
import { execFileSync, spawnSync } from 'node:child_process'
import { existsSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { homedir, tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { CARDS } from '../src/game/cards'
import { levelsOpen, MAX_GROUPS, MAX_MEALS } from '../src/game/economy'
import { FOES } from '../src/game/foes'
import { deckSize, LEVELS, PER_WORLD, WORLDS } from '../src/game/levels'
import type { CardDef, FoeDef, LevelDef, WorldId } from '../src/game/types'
import { GAME } from '../src/lib/copy'

const HERE = dirname(fileURLToPath(import.meta.url))
const FRONT = resolve(HERE, '..')
const DOCS = resolve(FRONT, '../docs/game')
const OUT = join(DOCS, 'Fridge_Fight_odigos.pdf')
type Profile = { empty: number; all_cards: number; all_median: number | null; meals_per_day: number; groups_per_day: number
  by_day: { owned: number }[]; cards: Record<string, { got: number; median: number | null }> }
const P = JSON.parse(readFileSync(join(DOCS, 'tuning/packs.json'), 'utf-8')) as {
  version: string; children: number; chance: number[][]; dry_limit: number; set_opens_at: number[]
  example: { day: number; meals: number; groups: number; logged: number; chance: number; sure: boolean; cards: string[] }[]
  profiles: Record<'light' | 'typical' | 'full', Profile> }

const uri = (path: string, mime: string): string => `data:${mime};base64,${readFileSync(path).toString('base64')}`
const svg = (rel: string): string => uri(join(FRONT, 'src/game/assets', rel), 'image/svg+xml')
const shot = (n: string): string => uri(join(DOCS, 'guide', `${n}.webp`), 'image/webp')
const font = (f: string): string => uri(join(FRONT, 'public/fonts', f), 'font/woff2')
const foeImg = (f: FoeDef): string => svg(existsSync(join(FRONT, 'src/game/assets/foes', f.id, 'walk-1.svg')) ? `foes/${f.id}/walk-1.svg` : `foes/${f.id}/s1-walk-1.svg`)
const el = (n: number): string => String(+n.toFixed(2)).replace('.', ',')
const pct = (x: number): string => `${Math.round(x * 100)}%`
const pos = (v: number): string => `${el(v)} ${v === 1 ? 'θέση' : 'θέσεις'}`
const cardOf = (id: string): CardDef => CARDS.find((c) => c.id === id)!
const WORLD: Record<WorldId, string> = GAME.levels.worlds
/** Ημέρες καταγραφής που χρειάζεται μια πίστα για να ανοίξει. */
const dayOf = (level: number): number => { let d = 0; while (levelsOpen(d) < level) d++; return d }

const ROLE: Record<CardDef['role'], string> = { ice: 'Βγάζει παγάκια', shoot: 'Ρίχνει', wall: 'Τοίχος', control: 'Καθυστερεί', burst: 'Μία φορά, δυνατά', support: 'Βοηθά τα άλλα' }
const FOE_ROLE: Record<FoeDef['role'], string> = { basic: 'Βασικός', swarm: 'Τρεις μαζί', armored: 'Με θωράκιση', fast: 'Γρήγορος', special: 'Με κόλπο', boss: 'Αφεντικό' }
const PARAM: Record<string, (v: number, c: CardDef) => string> = {
  damage: (v, c) => (c.role === 'burst' ? `ζημιά ${el(v)}` : `ζημιά ${el(v)} ανά βολή`), every_s: (v, c) => (c.role === 'control' ? `κάθε ${el(v)} δ` : `βολή κάθε ${el(v)} δ`),
  first_ice_s: (v) => `πρώτο παγάκι στα ${el(v)} δ`, ice_every_s: (v) => `μετά κάθε ${el(v)} δ`,
  range_cells: (v) => `φτάνει ${pos(v)}`,
  slow: (v) => `ταχύτητα εχθρών στο ${pct(v)}`, slow_boss: (v) => `αφεντικά στο ${pct(v)}`, damage_per_s: (v) => `ζημιά ${el(v)} το δευτερόλεπτο`,
  fuse_s: (v) => `σκάει σε ${el(v)} δ`, radius_cells: (v) => `ακτίνα ${pos(v)}`, shelves: (v) => `και ${el(v)} ράφι πάνω και κάτω`,
  splash_damage: (v) => `πιτσίλισμα ${el(v)}`, splash_cells: (v) => `έως ${pos(v)} μακριά`, max_targets: (v) => `έως ${el(v)} εχθρούς`,
  hold_s: (v) => `κρατά ${el(v)} δ`, boss_slow_s: (v) => `αφεντικά αργούν ${el(v)} δ`, on_break_stick_s: (v) => `κολλά για ${el(v)} δ`, stick_targets: (v) => `έως ${el(v)} εχθρούς`,
  bounce_cells: (v) => `σπρώχνει ${pos(v)}`, bounce_every_s: (v) => `κάθε ${el(v)} δ`, delay_s: (v) => `ξεκινά σε ${el(v)} δ`,
  push_cells: (v) => `σπρώχνει ${pos(v)}`, boss_push_cells: (v) => `σπρώχνει τα αφεντικά ${pos(v)}`, bounces: (v) => `${el(v)} αναπηδήσεις`,
  armor_multiplier: (v) => `×${el(v)} στη θωράκιση`, warm_cells: (v) => `ζεσταίνει ${pos(v)} γύρω`, slide_cells: (v) => `γλιστρούν ${pos(v)}`, lasts_s: (v) => `κρατά ${el(v)} δ`,
  targets: (v) => `${el(v)} εχθρό`, burst: (v) => `${el(v)} βολές στη σειρά`, heal_per_s: (v) => `γιατρεύει ${el(v)} το δευτερόλεπτο`, rate_multiplier: (v) => `ρυθμός ×${el(v)}`,
}
const params = (c: CardDef): string => {
  const out = Object.entries(c.params as Record<string, unknown>).filter(([k, v]) => typeof v === 'number' && PARAM[k]).map(([k, v]) => PARAM[k](v as number, c))
  const p = c.params as Record<string, unknown>
  if (p.returns) out.push('επιστρέφει')
  if (p.pierce) out.push('περνά μέσα από όλους')
  return out.join(', ')
}

const SET = GAME.cards.tiers
const PROF = { light: 'Λίγο', typical: 'Συνηθισμένο', full: 'Πολύ' } as const
const keys = Object.keys(PROF) as (keyof typeof PROF)[]
const when = (id: string, k: keyof typeof PROF): string => {
  const m = P.profiles[k].cards[id].median
  return m === null ? 'συνήθως όχι σε 84 ημέρες' : m === 1 ? '1η ημέρα' : `${m} ημέρες<br>${Math.round(m * P.profiles[k].meals_per_day)} γεύματα`
}

function cardBlock(c: CardDef): string {
  const get = c.set === 0 ? '<p class="get"><b>Πότε:</b> την έχει από την αρχή.</p>'
    : c.id === 'chickpeas' ? '<p class="get"><b>Πότε:</b> πάντα στο πακέτο της 1ης ημέρας με καταγραφή, με όποιο γεύμα.</p>'
      : `<p class="get"><b>Πότε:</b> μπορεί να βγει από την ${P.set_opens_at[c.set - 1]}η ημέρα καταγραφής. Στα μισά παιδιά έχει έρθει μετά από:</p>
        <table class="mini"><tr>${keys.map((k) => `<th>${PROF[k]}</th>`).join('')}</tr><tr>${keys.map((k) => `<td>${when(c.id, k)}</td>`).join('')}</tr></table>`
  return `<article class="card"><img src="${svg(`cards/${c.id}.svg`)}"><div>
    <h4>${c.name_el}</h4><p class="tags"><span>${ROLE[c.role]}</span><span>${GAME.cards.tier[c.set]}</span></p>
    <p><b>${c.effect_el}.</b></p>
    <p class="nums">Κόστος ${c.cost} παγάκια · ${c.hp === null ? 'δεν μένει στο ράφι' : `αντοχή ${el(c.hp)}`} · ξανά σε ${el(c.cooldown_s)} δ</p>
    <p class="nums">${params(c)}</p>${get}</div></article>`
}
function foeBlock(f: FoeDef): string {
  const at = LEVELS.filter((l) => l.waves.some(([, id]) => id === f.id) || (f.role === 'boss' && l.modifier === 'mini-boss' && l.world === f.world))
  const L = at[0]
  return `<article class="card foe"><img src="${foeImg(f)}"><div>
    <h4>${f.name_el}</h4><p class="tags"><span>${FOE_ROLE[f.role]}</span><span>${WORLD[f.world]}</span></p>
    <p>${f.about_el}</p><p><b>Κόλπο:</b> ${f.tip_el}</p>
    <p class="nums">Αντοχή ${el(f.hp)} · ταχύτητα ${el(f.speed_px_s)} · δάγκωμα ${el(f.bite_per_s)} το δευτερόλεπτο</p>
    <p class="get"><b>Πότε:</b> πρώτη φορά στην πίστα «${L.name_el}» (${dayOf(L.level) <= 1 ? 'από την αρχή' : `μετά από ${dayOf(L.level)} ημέρες καταγραφής`}). Εμφανίζεται σε ${at.length} πίστες.</p></div></article>`
}

const RULE: Record<string, string> = { 'door-opens': 'Η πόρτα ανοίγει κάθε 25 δ', 'door-opens-often': 'Η πόρτα ανοίγει κάθε 14 δ', dark: 'Σκοτάδι', blackout: 'Κόβεται το ρεύμα στη μέση',
  cold: 'Κρύο: παγώνουν φαγητά', blizzard: 'Χιονοθύελλα', 'low-ice': 'Λίγα παγάκια' }
const MOD: Record<string, string> = { 'half-ice': 'Τα μισά παγάκια', 'deck-4': 'Μόνο 4 φαγητά', 'no-tap-move': 'Χωρίς τη βοήθεια του Ταπ', 'fast-foes': 'Γρήγοροι εχθροί (×1,25)',
  'foreign-rule': 'Κανόνας από τον επόμενο κόσμο', 'mini-boss': 'Μικρό αφεντικό προς το τέλος' }
const NEW: Record<string, string> = { 'place-and-collect': 'Βάζω φαγητό, μαζεύω παγάκια', 'tap-move': 'Το κόλπο του Ταπ', 'big-wave': 'Μεγάλο κύμα',
  boss: 'Αφεντικό', pairs: 'Έρχονται σε ζευγάρια', 'two-waves': 'Δύο μεγάλα κύματα', 'three-waves': 'Τρία μεγάλα κύματα', night: 'Οι εχθροί της Νύχτας' }
const special = (l: LevelDef): string => {
  const intro = l.introduces ? NEW[l.introduces] ?? FOES.find((f) => f.id === l.introduces)?.name_el ?? '' : ''
  const boss = l.waves.map(([, id]) => FOES.find((f) => f.id === id)!).find((f) => f.role === 'boss')
  return [...new Set([intro && !RULE[l.introduces ?? ''] ? `<b>${intro}</b>` : '', l.rule ? RULE[l.rule] : '', l.modifier ? MOD[l.modifier] : '', boss && l.introduces !== 'boss' ? 'Αφεντικό' : ''].filter(Boolean))].join(', ')
}
const levelTable = (w: WorldId): string => {
  const own = LEVELS.filter((l) => l.world === w)
  const half = (a: LevelDef[]): string => `<table class="lv"><tr><th>Πίστα</th><th>Ανοίγει</th><th>Τι έχει</th><th>Ράφια</th><th>Νίκες bot</th></tr>${a.map((l) =>
    `<tr><td>${l.name_el.split(' ')[1]}</td><td>${dayOf(l.level)}</td><td>${special(l)}</td><td>${l.shelves}${deckSize(l) < 5 ? `, ${deckSize(l)} φαγ.` : ''}</td><td>${pct((l as LevelDef & { bot_win_rate_draft: number }).bot_win_rate_draft)}</td></tr>`).join('')}</table>`
  return `<div class="two">${half(own.slice(0, 14))}${half(own.slice(14))}</div>`
}
const chances = (t: number[][]): string => `<table class="heat"><tr><th>Γεύματα</th>${[...Array(MAX_GROUPS + 1)].map((_, g) => `<th>${g} ${g === 1 ? 'ομάδα' : 'ομάδες'}${g === MAX_GROUPS ? ' ή περισσότερες' : ''}</th>`).join('')}</tr>
  <tr><td>0</td>${'<td>0%</td>'.repeat(MAX_GROUPS + 1)}</tr>${t.map((r, m) => `<tr><td>${m + 1}${m + 1 === MAX_MEALS ? ' ή περισσότερα' : ''}</td>${r.map((x) => `<td style="background:rgba(255,90,31,${(x * 0.62).toFixed(2)})">${pct(x)}</td>`).join('')}</tr>`).join('')}</table>`
const ch = (m: number, g: number): string => pct(P.chance[m - 1][g])
const growth = (): string => `<table><tr><th>Ημέρες καταγραφής</th>${keys.map((k) => `<th>${PROF[k]}: κάρτες</th>`).join('')}<th>Ανοιχτές πίστες</th></tr>${[1, 3, 7, 14, 21, 28, 42, 56, 84].map((d) =>
  `<tr><td>${d}</td>${keys.map((k) => `<td>${Math.round(P.profiles[k].by_day[d - 1].owned)} από 27</td>`).join('')}<td>${levelsOpen(d)}</td></tr>`).join('')}</table>`
const diary = (): string => `<table><tr><th>Ημέρα</th><th>Τι κατέγραψε</th><th>Πιθανότητα</th><th>Το πακέτο το επόμενο πρωί</th><th>Πίστες</th></tr>${P.example.map((r) =>
  `<tr><td>${r.day}</td><td>${r.meals ? `${r.meals} γεύματα, ${r.groups} ${r.groups === 1 ? 'ομάδα' : 'ομάδες'}` : 'τίποτα'}</td><td>${r.sure ? 'σίγουρη κάρτα' : pct(r.chance)}</td><td>${r.cards.length
    ? r.cards.map((id) => `<b>${cardOf(id).name_el}</b>`).join('') : 'Έλα πάλι αύριο'}</td><td>${levelsOpen(r.logged)}</td></tr>`).join('')}</table>`

const first = (w: WorldId): number => WORLDS.indexOf(w) * PER_WORLD + 1
const T = P.profiles
const html = `<!DOCTYPE html><html lang="el"><head><meta charset="utf-8"><title>Fridge Fight: οδηγός του παιχνιδιού</title><style>
@font-face{font-family:S;src:url(${font('SofiaSans-greek.woff2')});font-weight:400 800;unicode-range:U+0370-03FF}
@font-face{font-family:S;src:url(${font('SofiaSans-latin.woff2')});font-weight:400 800;unicode-range:U+0000-00FF,U+2000-206F,U+2212}
@font-face{font-family:D;src:url(${font('SofiaSansExtraCondensed-Italic-greek.woff2')});font-weight:800 900;font-style:italic;unicode-range:U+0370-03FF}
@font-face{font-family:D;src:url(${font('SofiaSansExtraCondensed-Italic-latin.woff2')});font-weight:800 900;font-style:italic;unicode-range:U+0000-00FF,U+2000-206F}
@page{size:A4;margin:16mm 15mm 17mm;@bottom-right{content:counter(page);font:600 9pt S,sans-serif;color:#4f5770}@bottom-left{content:"Fridge Fight, οδηγός του παιχνιδιού";font:500 9pt S,sans-serif;color:#4f5770}}
*{box-sizing:border-box}body{margin:0;font:400 10.4pt/1.48 S,sans-serif;color:#0d1220;-webkit-print-color-adjust:exact;print-color-adjust:exact}
h1,h2,h3,h4{font-family:D,sans-serif;font-style:italic;font-weight:900;line-height:1.08;margin:0;break-after:avoid}
h2{font-size:25pt;margin:0 0 4mm}h3{font-size:16pt;margin:6mm 0 2mm}h4{font-size:15pt}
section{break-before:page}p{margin:0 0 2.6mm}ul,ol{margin:0 0 3mm;padding-left:5.5mm}li{margin-bottom:1.3mm}
.cover{display:grid;grid-template-columns:1fr 62mm;gap:10mm;align-items:center;margin-bottom:7mm}.cover img.t{width:92mm;display:block;margin-bottom:6mm}.cover .lead{font-size:13pt;line-height:1.45}
.shot{border:1.1mm solid #0b1230;border-radius:5mm;width:100%;display:block}.shots{display:grid;grid-template-columns:repeat(4,1fr);gap:4mm;margin:3mm 0 4mm;break-inside:avoid}.shots figure{margin:0}.shots figcaption{font-size:8.8pt;line-height:1.3;margin-top:1.5mm;color:#4f5770}
table{border-collapse:collapse;width:100%;margin:1mm 0 4mm;font-size:9.4pt;break-inside:avoid;font-variant-numeric:tabular-nums}th{text-align:left;font-weight:700;border-bottom:.5mm solid #0b1230;padding:1.2mm 1.6mm;vertical-align:bottom;line-height:1.25}td{border-bottom:.2mm solid #cfd5e2;padding:1.2mm 1.6mm;vertical-align:top;line-height:1.35}
.heat td{text-align:center;font-weight:600;padding:.65mm 1.6mm}.heat{margin-bottom:2mm}.heat td:first-child{text-align:left}.heat th:not(:first-child){text-align:center}
.box{background:#e9f0f9;border-radius:3.5mm;padding:4mm 5mm 2mm;margin:3mm 0 4mm;break-inside:avoid}
.cards{display:grid;grid-template-columns:1fr 1fr;gap:3.5mm 5mm;align-items:start}.card{break-inside:avoid;display:grid;grid-template-columns:21mm 1fr;gap:3.5mm;border:.35mm solid #cfd5e2;border-radius:3.5mm;padding:3mm;font-size:8.9pt;line-height:1.36}.card>img{width:21mm;border-radius:2.5mm}.foe>img{background:#e9f0f9;padding:1.5mm}
.card p{margin:0 0 1.2mm}.tags{display:flex;gap:1.5mm;flex-wrap:wrap}.tags span{background:#e9f0f9;border-radius:1.4mm;padding:.2mm 1.8mm;font-weight:700;font-size:8pt}.nums{color:#3c445c}.get{margin-top:1.6mm!important}
.mini{font-size:7.9pt;margin:0}.mini th,.mini td{padding:.6mm .8mm;border:0}.mini th{border-bottom:.25mm solid #9aa3b8}
.two{display:grid;grid-template-columns:1fr 1fr;gap:5mm;align-items:start}.lv{font-size:7.9pt}.lv th,.lv td{padding:.85mm 1mm}
.case{break-inside:avoid;margin-bottom:4.2mm}.case h3{margin:0 0 1mm;font-size:14pt}.w{display:flex;align-items:center;gap:3mm;margin-top:6mm}.w img{width:11mm}.toc{columns:2}
</style></head><body>
<div class="cover"><div><img class="t" src="${svg('ui/title-line.svg')}"><h1 style="font-size:21pt;margin-bottom:4mm">Οδηγός του παιχνιδιού</h1>
<p class="lead">Το παιδί καταγράφει τα γεύματά του. Κάθε πρωί ανοίγει ένα πακέτο που μπορεί να έχει μια καινούρια κάρτα. Με τις κάρτες προστατεύει το ψυγείο από τη μούχλα, σε 84 πίστες.</p></div><img class="shot" src="${shot('door')}"></div>
<div class="box"><h3 style="margin-top:0">Με μια ματιά</h3><ul>
<li><b>Ένα πακέτο κάθε πρωί</b>, για τη χθεσινή ημέρα. Συχνά είναι άδειο και γράφει «Έλα πάλι αύριο».</li>
<li><b>Περισσότερα γεύματα και περισσότερες ομάδες τροφίμων</b> δίνουν μεγαλύτερη πιθανότητα: από ${ch(1, 0)} έως ${ch(4, 5)}.</li>
<li><b>Μόνο επιβράβευση.</b> Κανένα φαγητό δεν μειώνει την πιθανότητα και τίποτα δεν αφαιρείται. Όποιο παιδί καταγράφει λιγότερο, απλώς μαζεύει κάρτες πιο αργά.</li>
<li><b>Τρεις κόσμοι με 28 πίστες:</b> Μέρα, Νύχτα, Κατάψυξη, με αυτή τη σειρά. Κάθε ημέρα καταγραφής ανοίγει μία πίστα.</li>
<li><b>Κάθε φαγητό έχει πάντα τις ίδιες ιδιότητες.</b> Δεν υπάρχουν διπλές κάρτες, επίπεδα ή αναβαθμίσεις. Το παιδί γίνεται καλύτερο επειδή έχει περισσότερα φαγητά να διαλέξει.</li>
<li><b>27 κάρτες</b> (όλες στην ενότητα 7) και <b>18 εχθροί</b>, έξι σε κάθε κόσμο.</li></ul></div>
<h3>Περιεχόμενα</h3><ol class="toc"><li>Ο κύκλος μιας ημέρας</li><li>Το πακέτο: πιθανότητες και κανόνες</li><li>Πόσο γρήγορα μαζεύονται οι κάρτες</li><li>Πώς παίζεται μια μάχη</li><li>Παραδείγματα χρήσης</li><li>Όλες οι πίστες</li><li>Όλες οι κάρτες</li><li>Όλοι οι εχθροί</li><li>Για την ομάδα: τι αλλάζει πού, και τι δεν ξέρουμε</li></ol>

<section><h2>1. Ο κύκλος μιας ημέρας</h2><ol>
<li><b>Το παιδί καταγράφει γεύματα</b> όπως πάντα. Στην οθόνη «Κάρτες» βλέπει το «Αυριανό πακέτο»: πόσα γεύματα και πόσες ομάδες τροφίμων μετρούν ως τώρα.</li>
<li><b>Τη νύχτα</b> ο server υπολογίζει ένα πακέτο για κάθε παιδί της ομάδας παρέμβασης, από τα γεύματα της ημέρας που τελείωσε.</li>
<li><b>Το πρωί</b> εμφανίζεται η κουκκίδα στις Κάρτες και ενεργοποιείται το κουμπί «Άνοιξε το πακέτο»: βγαίνει μία κάρτα ή τίποτα. Μετά το κουμπί μένει ανενεργό και δείχνει σε πόση ώρα έρχεται το επόμενο (στις 03:00).</li>
<li><b>Οι κάρτες μπαίνουν στη συλλογή.</b> Είναι πάντα κάρτα που το παιδί δεν είχε. Όταν τις μαζέψει όλες, δεν έρχονται άλλα πακέτα· οι πίστες συνεχίζουν να ανοίγουν.</li>
<li><b>Με το πρώτο γεύμα κάθε ημέρας</b> ανοίγει και μία νέα πίστα. Αυτό γίνεται αμέσως, χωρίς να περιμένει το πρωί.</li></ol>
<div class="shots"><figure><img class="shot" src="${shot('pack-closed')}"><figcaption>Το σακουλάκι πριν ανοίξει</figcaption></figure><figure><img class="shot" src="${shot('pack-new')}"><figcaption>Νέα κάρτα</figcaption></figure><figure><img class="shot" src="${shot('pack-empty')}"><figcaption>Άδειο πακέτο</figcaption></figure><figure><img class="shot" src="${shot('cards')}"><figcaption>Η συλλογή: όσες λείπουν μένουν κλειδωμένες</figcaption></figure></div>
<p>Αν το παιδί λείψει μερικές ημέρες, όσα πακέτα μαζεύτηκαν ανοίγουν μαζί σε ένα σακουλάκι, ώστε να μη βρει μια σειρά από άδεια. Τα πακέτα δεν λήγουν. Το πακέτο ανοίγει και χωρίς σύνδεση, αν η εφαρμογή έχει προλάβει να το κατεβάσει.</p></section>

<section><h2>2. Το πακέτο: πιθανότητες και κανόνες</h2><h3 style="margin-top:0">Πιθανότητα να έχει κάρτα</h3>${chances(P.chance)}
<p>Ένα πακέτο έχει το πολύ μία κάρτα. Οι πιθανότητες είναι χαμηλές, ώστε οι 24 κάρτες των πακέτων να φτάνουν για το μεγαλύτερο μέρος των 84 ημερών.</p>
<h3>Τι μετρά</h3><ul><li><b>Γεύματα:</b> όσα κατέγραψε και επιβεβαίωσε το παιδί εκείνη την ημέρα, έως ${MAX_MEALS}.</li>
<li><b>Ομάδες τροφίμων:</b> λαχανικά, φρούτα, όσπρια, ολικής άλεσης, γαλακτοκομικά, ψάρια, ξηροί καρποί, έως ${MAX_GROUPS}. Κάθε ομάδα μετρά μία φορά την ημέρα.</li>
<li><b>Τα υπόλοιπα φαγητά</b> (γλυκά, αναψυκτικά, κρέας και άλλα) δεν προσθέτουν ομάδα και δεν αφαιρούν τίποτα. Το γεύμα τους μετρά κανονικά ως γεύμα.</li></ul>
<h3>Κανόνες που προστατεύουν το παιδί</h3><ul>
<li><b>Πρώτη ημέρα:</b> το πρώτο πακέτο με καταγραφή έχει πάντα κάρτα, τα Ρεβίθια.</li>
<li><b>Δίχτυ:</b> μετά από πέντε άδεια πακέτα στη σειρά, σε ημέρες με καταγραφή, το επόμενο έχει σίγουρα κάρτα.</li>
<li><b>Ημέρα χωρίς καταγραφή:</b> το πακέτο της είναι άδειο. Δεν μηδενίζει τίποτα και δεν υπάρχει «σερί» που χάνεται.</li>
<li><b>Όρια:</b> πέρα από ${MAX_MEALS} γεύματα και ${MAX_GROUPS} ομάδες η πιθανότητα δεν ανεβαίνει, ώστε να μην υπάρχει λόγος να γράφει ή να τρώει κανείς παραπάνω.</li></ul>
<h3>Ποια κάρτα βγαίνει</h3><table><tr><th>Βαθμίδα</th><th>Μπαίνει στα πακέτα</th><th>Κάρτες</th></tr>${[1, 2, 3].map((s) => `<tr><td><b>${SET[s]}</b></td><td>από την ${P.set_opens_at[s - 1]}η ημέρα καταγραφής</td><td>${CARDS.filter((c) => c.set === s).map((c) => c.name_el).join(', ')}</td></tr>`).join('')}</table>
<p>Οι ημέρες μετρούν συνολικά, όχι συνεχόμενα. Όσο περισσότερες ομάδες τροφίμων έχει η ημέρα, τόσο πιο συχνά η κάρτα έρχεται από την πιο νέα βαθμίδα. Αν το παιδί έχει ήδη όλες τις κάρτες που έχουν μπει ως τώρα στα πακέτα, το πακέτο βγαίνει άδειο ώσπου να μπει η επόμενη βαθμίδα.</p><p><b>Η βαθμίδα είναι σταθερή για κάθε φαγητό</b> και φαίνεται με χρώμα και με έναν, δύο ή τρεις ρόμβους. Δείχνει μόνο πόσο δύσκολα βγαίνει η κάρτα, όχι ποιο φαγητό είναι καλύτερο. Η «Πίτα με καλαμάκι» και το «Σπανάκι» είναι και τα δύο επικές κάρτες.</p></section>

<section style="break-before:auto;margin-top:9mm"><h2>3. Πόσο γρήγορα μαζεύονται οι κάρτες</h2><p>Οι αριθμοί βγαίνουν από προσομοίωση ${P.children.toLocaleString('el')} παιδιών για κάθε τύπο, με τους πραγματικούς κανόνες του server. Οι τρεις τύποι είναι παραδοχές, όχι μετρήσεις από παιδιά.</p>
<table><tr><th>Τύπος παιδιού</th><th>Γεύματα την ημέρα</th><th>Ομάδες την ημέρα</th><th>Άδεια πακέτα</th><th>Παιδιά που μάζεψαν όλες τις κάρτες σε 84 ημέρες</th><th>Τα μισά τις έχουν όλες</th></tr>${keys.map((k) => `<tr><td><b>${PROF[k]}</b></td><td>${el(T[k].meals_per_day)}</td><td>${el(T[k].groups_per_day)}</td><td>${pct(T[k].empty)}</td><td>${pct(T[k].all_cards)}</td><td>${T[k].all_median ? `στην ${T[k].all_median}η ημέρα` : 'όχι σε 84 ημέρες'}</td></tr>`).join('')}</table>
<p>«Άδεια πακέτα» εδώ είναι μόνο όσα ήρθαν από ημέρες με καταγραφή. Ο επόμενος πίνακας δείχνει πόσες κάρτες έχει κατά μέσο όρο ένα παιδί, μαζί με τις τρεις αρχικές.</p>${growth()}</section>

<section><h2>4. Πώς παίζεται μια μάχη</h2><div class="shots"><figure><img class="shot" src="${shot('levels')}"><figcaption>Διαλέγει κόσμο και πίστα</figcaption></figure><figure><img class="shot" src="${shot('picker')}"><figcaption>Διαλέγει έως πέντε φαγητά</figcaption></figure><figure><img class="shot" src="${shot('battle')}"><figcaption>Παίζει: φαγητά στα ράφια, εχθροί από τα δεξιά</figcaption></figure><figure><img class="shot" src="${shot('lose')}"><figcaption>Το μήνυμα μετά από ήττα</figcaption></figure></div>
${GAME.manual.sections.filter((s) => ['play', 'tap', 'lose'].includes(s.id)).map((s) => `<h3>${s.title}</h3><ul>${s.items.map((t) => `<li>${t}</li>`).join('')}</ul>`).join('')}
<h3>Παγάκια στη μάχη</h3><p>Τα παγάκια υπάρχουν μόνο μέσα στη μάχη, για να μπαίνουν φαγητά στα ράφια. Κάθε μάχη ξεκινά με 6 (η πρώτη πίστα με 4). Δεν μαζεύονται από μάχη σε μάχη και δεν αγοράζουν κάρτες.</p>
<h3>Χειρισμός</h3><p>Με το δάχτυλο: πάτημα στο φαγητό και μετά στο ράφι, ή σύρσιμο. Με πληκτρολόγιο: 1 έως 5 για φαγητό, βελάκια για τη θέση, Enter για τοποθέτηση, Esc για ακύρωση. Η μάχη σταματά μόνη της όταν ανοίγουν οι οδηγίες με το «?» ή όταν το παιδί αλλάξει εφαρμογή.</p></section>

<section><h2>5. Παραδείγματα χρήσης</h2>
<div class="case"><h3>Μια γεμάτη ημέρα</h3><p>Πρωινό με γιαούρτι και μήλο, δεκατιανό με καρύδια, φακές με σαλάτα το μεσημέρι, τοστ το βράδυ. Τέσσερα γεύματα, πέντε ομάδες: γαλακτοκομικά, φρούτα, ξηροί καρποί, όσπρια, λαχανικά. Πιθανότητα για κάρτα <b>${ch(4, 5)}</b>.</p></div>
<div class="case"><h3>Μια ημέρα με σουβλάκι και αναψυκτικό</h3><p>Ένα γεύμα χωρίς ομάδα που μετρά: <b>${ch(1, 0)}</b>. Αν το ίδιο παιδί είχε καταγράψει και ένα φρούτο το απόγευμα, θα ήταν δύο γεύματα και μία ομάδα: <b>${ch(2, 1)}</b>. Το αναψυκτικό δεν αφαίρεσε τίποτα.</p></div>
<div class="case"><h3>Το παιδί ξέχασε να καταγράψει</h3><p>Το πακέτο της ημέρας είναι άδειο: «Έλα πάλι αύριο». Κρατά όλες τις κάρτες και τις πίστες του. Δεν εμφανίζεται κανένα μήνυμα ότι έχασε κάτι.</p></div>
<div class="case"><h3>Επιστροφή μετά από μία εβδομάδα</h3><p>Βρίσκει ένα σακουλάκι για όλες τις ημέρες που έλειπε. Αν κάποιο πακέτο από πριν είχε κάρτα, τη βρίσκει εκεί· τα άδεια δεν φαίνονται ένα ένα.</p></div>
<div class="case"><h3>Πέντε άδεια στη σειρά</h3><p>Καταγράφει ένα γεύμα την ημέρα χωρίς ομάδα που μετρά, και πέντε πακέτα βγαίνουν άδεια. Το έκτο, με όποιο γεύμα κι αν καταγράψει, έχει σίγουρα κάρτα.</p></div>
<div class="case"><h3>Χάνει την ίδια πίστα</h3><p>Κάθε φορά βλέπει: «${GAME.end.lose_hint}» Μετά την τρίτη ήττα ο Ταπ προσφέρει ένα καπάκι και 4 παγάκια παραπάνω.</p></div>
<div class="case"><h3>Μάζεψε όλες τις κάρτες</h3><p>Στη θέση του αυριανού πακέτου βλέπει «${GAME.door.complete}» και δεν έρχονται άλλα πακέτα. Κάθε ημέρα καταγραφής ανοίγει ακόμα μία πίστα, ως την 84η.</p></div>
<div class="case"><h3>Παίζει χωρίς σύνδεση</h3><p>Αφού ανοίξει μία φορά τις Κάρτες με σύνδεση, το παιχνίδι παίζει και χωρίς. Αν ανοίξει πακέτο, οι κάρτες μετρούν αμέσως και ο server ενημερώνεται μόλις βρεθεί σύνδεση.</p></div>
<div style="break-inside:avoid"><h3>Δύο εβδομάδες ενός παιδιού</h3><p>Βγαλμένο από τους πραγματικούς κανόνες, με δύο ημέρες χωρίς καταγραφή. Με άλλη τύχη οι κάρτες θα ήταν άλλες.</p>${diary()}</div></section>

<section><h2>6. Όλες οι πίστες</h2><p>Η στήλη «Ανοίγει» δείχνει πόσες ημέρες καταγραφής χρειάζονται συνολικά. «Νίκες bot» είναι πόσες από 120 μάχες κερδίζει ένα μέτριο πρόγραμμα με τις κάρτες που έχει συνήθως ένα παιδί εκείνη την ημέρα. Δείχνει τη σχετική δυσκολία, όχι πόσο συχνά θα κερδίζουν τα παιδιά.</p>
${WORLDS.map((w, i) => `<div${i ? ' style="break-before:page"' : ''}><div class="w" style="margin-top:${i ? 0 : 3}mm"><img src="${svg(`ui/world-${w}.svg`)}"><h3 style="margin:0">${WORLD[w]}: ${dayOf(first(w)) === 0 ? 'από την αρχή' : `από την ${dayOf(first(w))}η ημέρα καταγραφής`}</h3></div><p style="margin-top:2mm">${({ day: 'Μαθαίνει το παιχνίδι. Όταν ανοίγει η πόρτα του ψυγείου, οι εχθροί μένουν ακίνητοι για λίγο.', night: 'Σκοτάδι: το παιδί βλέπει μόνο γύρω από τα φαγητά του. Κάποτε κόβεται και το ρεύμα.', freezer: 'Το πιο δύσκολο μέρος. Τα φαγητά παγώνουν και θέλουν τρία χτυπήματα στον πάγο. Στην τελευταία πίστα έρχονται δύο αφεντικά.' } as Record<WorldId, string>)[w]}</p>${levelTable(w)}</div>`).join('')}</section>

<section><h2>7. Όλες οι κάρτες</h2><p>Κάτω από κάθε κάρτα είναι οι ημέρες καταγραφής και τα γεύματα που χρειάζονται ώσπου να την έχουν τα μισά παιδιά, για τους τρεις τύπους της ενότητας 3 (λίγο, συνηθισμένο, πολύ). Οι κάρτες της ίδιας βαθμίδας έχουν την ίδια πιθανότητα, άρα και σχεδόν ίδιες ημέρες: ποια θα έρθει πρώτη είναι τύχη. Χρόνοι σε δευτερόλεπτα (δ). Μία «θέση» είναι ένα από τα πέντε τετράγωνα του ραφιού.</p>
${[0, 1, 2, 3].map((s) => `<h3>${SET[s]}${s ? `: από την ${P.set_opens_at[s - 1]}η ημέρα καταγραφής` : ''}</h3><div class="cards">${CARDS.filter((c) => c.set === s).map(cardBlock).join('')}</div>`).join('')}</section>

<section><h2>8. Όλοι οι εχθροί</h2><p>Οι εχθροί είναι μούχλα, μυρωδιές, έντομα, αποφάγια και πάγος, ποτέ κάποιο φαγητό. Η αντοχή είναι η βασική και μεγαλώνει στις πιο δύσκολες πίστες. Η ταχύτητα είναι σε μονάδες του ταμπλό το δευτερόλεπτο: μία θέση είναι 62.</p>
${WORLDS.map((w) => `<h3>${WORLD[w]}</h3><div class="cards">${FOES.filter((f) => f.world === w).map(foeBlock).join('')}</div>`).join('')}</section>

<section><h2>9. Για την ομάδα</h2><h3 style="margin-top:0">Πού αλλάζει τι</h3><table><tr><th>Τι</th><th>Αρχείο</th></tr>
<tr><td>Πιθανότητες, όρια, ομάδες που μετρούν, πότε μπαίνει κάθε βαθμίδα καρτών</td><td>backend/rule_engine/card_rules.py</td></tr>
<tr><td>Πόσες πίστες ανοίγουν ανά ημέρα</td><td>backend/app/services/card_service.py (levels_open)</td></tr>
<tr><td>Κάρτες, εχθροί, πίστες</td><td>frontend/src/game/data/*.json</td></tr><tr><td>Κείμενα και τίτλοι</td><td>frontend/src/lib/copy.ts (GAME)</td></tr>
<tr><td>Προσομοίωση πακέτων</td><td>scripts/simulate_packs.py</td></tr><tr><td>Αυτό το PDF</td><td>npm run game:guide (frontend)</td></tr></table>
<h3>Τι θέλει απόφαση ή έγκριση</h3><ul>
<li><b>Τυχαία ανταμοιβή σε παιδιά.</b> Πακέτα που συχνά είναι άδεια μοιάζουν με τα πακέτα εμπορικών παιχνιδιών. Εδώ δεν υπάρχουν χρήματα, ανταλλαγές ή λήξη, αλλά ο παιδίατρος και η Επιτροπή Ηθικής πρέπει να δουν τον μηχανισμό.</li>
<li><b>Οι ομάδες που μετρούν</b> θέλουν έγκριση από διαιτολόγο.</li>
<li><b>Η Κατάψυξη ανοίγει στις ${dayOf(first('freezer'))} ημέρες καταγραφής.</b> Σε μελέτη 84 ημερών, παιδί που καταγράφει λιγότερο από τις δύο στις τρεις ημέρες δεν θα τη δει.</li>
<li><b>Το μήνυμα της ήττας</b> προτρέπει για καταγραφή και νέα φαγητά. Αξίζει να φανεί στην πιλοτική αν κάποιο παιδί το διαβάζει ως πίεση.</li></ul>
<h3>Τι δεν ξέρουμε ακόμα</h3><ul><li>Οι τρεις τύποι παιδιών είναι παραδοχές. Μετά την πιλοτική πρέπει να μπουν πραγματικές συχνότητες καταγραφής.</li><li>Η δυσκολία ρυθμίστηκε με πρόγραμμα, όχι με παιδιά.</li><li>Το παιχνίδι έχει ελεγχθεί σε Chromium υπολογιστή, όχι σε πραγματικά κινητά.</li></ul></section>
</body></html>`

function chrome(): string {
  if (process.env.CHROME_BIN) return process.env.CHROME_BIN
  for (const n of ['google-chrome', 'chromium', 'chromium-browser']) { const r = spawnSync('which', [n], { encoding: 'utf-8' }); if (r.status === 0) return r.stdout.trim() }
  const cache = join(homedir(), '.cache/ms-playwright')
  if (existsSync(cache)) for (const d of readdirSync(cache).filter((x) => /^chromium-\d+$/.test(x)).sort().reverse())
    for (const p of ['chrome-linux64/chrome', 'chrome-linux/chrome']) if (existsSync(join(cache, d, p))) return join(cache, d, p)
  throw new Error('Δεν βρέθηκε Chromium: δώσε CHROME_BIN')
}
const tmp = mkdtempSync(join(tmpdir(), 'fridge-guide-'))
const page = join(tmp, 'guide.html')
writeFileSync(page, html)
execFileSync(chrome(), ['--headless', '--disable-gpu', '--no-first-run', `--user-data-dir=${join(tmp, 'profile')}`, '--no-pdf-header-footer', '--virtual-time-budget=4000', `--print-to-pdf=${OUT}`, pathToFileURL(page).href], { stdio: 'pipe', timeout: 60_000 })
// Αντίγραφο των κειμένων για ανάγνωση (το ελέγχει το tests/gameData.test.ts)
writeFileSync(join(DOCS, 'copy.el.json'), `${JSON.stringify(GAME, null, 2)}\n`)
console.log(OUT)
