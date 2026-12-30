/**
 * Fridge Fight: κατάσταση του παιχνιδιού. Ελαφρύ store (χωρίς τα δεδομένα του παιχνιδιού), γιατί το φορτώνει και το
 * App για την τελεία των Καρτών· ποιες κάρτες και σε τι επίπεδο το βγάζουν οι οθόνες του παιχνιδιού (economy.ts).
 *
 * Server (η αλήθεια): GET /game/state → ανοιχτές πίστες, αντίτυπα καρτών, σημερινή ημέρα. Κρατιέται και τοπικά, ώστε το
 * παιχνίδι να παίζει εκτός σύνδεσης με ό,τι έχει ήδη ανοίξει.
 * Τοπικά (localStorage, ΔΕΝ στέλνονται ποτέ, κανόνας 10): τελευταία τράπουλα, καπάκια ανά πίστα, ήττες ανά πίστα (για
 * την προσφορά βοήθειας), σίγαση, πακέτα που άνοιξαν χωρίς σύνδεση, ποια πίστα ανακοινώθηκε στο S11.
 *
 * Κλειδί: `pyramid.game.v1.<sub>`, όπου sub το ψευδώνυμο id συμμετέχοντα από το JWT (lib/jwt.ts), ό,τι χρησιμοποιεί
 * ήδη η ουρά offline για να ξέρει σε ποιον ανήκει. Ποτέ το κλειδί πρόσβασης: δεν αποθηκεύεται πουθενά.
 * Έξοδος: ΔΕΝ σβήνει (το παιδί ξαναμπαίνει και βρίσκει τα καπάκια του). Ανάκληση συγκατάθεσης: γίνεται από την κονσόλα
 * και η συσκευή παίρνει απλώς 401, ίδιο με τη λήξη (σκόπιμα, ίδια απάντηση). Άρα σβήνουμε στη μόνη στιγμή που ξέρουμε ότι
 * ο προηγούμενος δεν είναι πια εδώ: είσοδος ΑΛΛΟΥ συμμετέχοντα (όπως η συνομιλία, auth.forgetChild) → forgetOthers().
 * Επίσης «Καθάρισε παιχνίδι» στο DevPanel.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { ApiError } from '@/api/client'
import { getGameState, listCards, openCard, type Card } from '@/api/cards'
import type { GameToday } from '@/api/cards'
import { useMealsStore } from './meals'

const PREFIX = 'pyramid.game.v1.'
const OWNER_KEY = 'pyramid.game.owner'
export const LOCAL_VERSION = 3
/** Πόσες κάρτες βγαίνουν από πακέτα (cards.json χωρίς τις 3 αρχικές· το ελέγχει test). */
export const PACK_CARDS = 24
/** DevPanel: ψεύτικα πακέτα· δεν στέλνονται ποτέ. */
export const DEV_PREFIX = 'dev-'

export type PendingPack = { id: string; cards: string[] }
export type ServerState = { levels_open: number; cards: string[]; today: GameToday | null; next_pack_at?: string }
export interface GameLocal {
  v: number
  deck: string[]
  lids: Record<string, number>
  losses: Record<string, number>
  mute: boolean
  pending: PendingPack[]
  server: ServerState | null
  announced: number
}

const fresh = (): GameLocal => ({ v: LOCAL_VERSION, deck: [], lids: {}, losses: {}, mute: false, pending: [], server: null, announced: 0 })

const isRecord = (x: unknown): x is Record<string, unknown> => typeof x === 'object' && x !== null && !Array.isArray(x)
function numMap(x: unknown, min: number, max: number): Record<string, number> {
  const out: Record<string, number> = {}
  if (isRecord(x)) for (const [k, v] of Object.entries(x)) if (typeof v === 'number' && Number.isInteger(v) && v >= min && v <= max) out[k] = v
  return out
}

/** Ασφαλής ανάγνωση: ό,τι δεν ταιριάζει πετιέται, άλλη έκδοση → καθαρή αρχή (τίποτα δεν κερδήθηκε τοπικά που να μην ξαναβγαίνει από τον server, εκτός από τα καπάκια). */
export function parseLocal(raw: string | null): GameLocal {
  if (!raw) return fresh()
  let d: unknown
  try { d = JSON.parse(raw) } catch { return fresh() }
  if (!isRecord(d) || d.v !== LOCAL_VERSION) return fresh()
  const ids = (x: unknown): string[] => (Array.isArray(x) ? x.filter((y): y is string => typeof y === 'string') : [])
  const day = isRecord(d.server) && isRecord(d.server.today) ? d.server.today : null
  const srv: ServerState | null = isRecord(d.server) && typeof d.server.levels_open === 'number'
    ? { levels_open: Math.max(1, Math.floor(d.server.levels_open)), cards: ids(d.server.cards),
        today: day && typeof day.day === 'string' && typeof day.meals === 'number' && typeof day.groups === 'number' ? { day: day.day, meals: day.meals, groups: day.groups } : null,
        ...(typeof d.server.next_pack_at === 'string' ? { next_pack_at: d.server.next_pack_at } : {}) }
    : null
  const pending = Array.isArray(d.pending) ? d.pending.filter((p): p is Record<string, unknown> => isRecord(p) && typeof p.id === 'string').map((p) => ({ id: String(p.id), cards: ids(p.cards) })) : []
  const seen = new Set<string>()
  return {
    v: LOCAL_VERSION,
    deck: Array.isArray(d.deck) ? d.deck.filter((x): x is string => typeof x === 'string').slice(0, 6) : [],
    lids: numMap(d.lids, 0, 4),
    losses: numMap(d.losses, 0, 9999),
    mute: d.mute === true,
    pending: pending.filter((p) => !seen.has(p.id) && !!seen.add(p.id)),
    server: srv,
    announced: typeof d.announced === 'number' && d.announced >= 0 ? Math.floor(d.announced) : 0,
  }
}

function readKey(key: string): string | null {
  try { return localStorage.getItem(key) } catch { return null }
}
function writeKey(key: string, value: string | null): void {
  try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value) } catch { /* private mode */ }
}

const union = (a: readonly string[], b: readonly string[]): string[] => [...new Set([...a, ...b])]

export const useGameStore = defineStore('game', () => {
  const sub = ref<string | null>(null)
  const local = ref<GameLocal>(fresh())
  const flushing = ref(false)
  const loading = ref(false)

  const key = (): string | null => (sub.value ? PREFIX + sub.value : null)
  function save(): void {
    const k = key()
    if (k) writeKey(k, JSON.stringify(local.value))
    useMealsStore().setPendingOpen(local.value.pending.map((p) => p.id))
  }
  function patch(p: Partial<GameLocal>): void {
    local.value = { ...local.value, ...p }
    save()
  }

  /** Ο συμμετέχων της συνεδρίας (sub του JWT). null: χωρίς συνεδρία, τίποτα δεν γράφεται. */
  function useParticipant(id: string | null): void {
    if (id === sub.value) return
    sub.value = id
    local.value = id ? parseLocal(readKey(PREFIX + id)) : fresh()
    useMealsStore().setPendingOpen(local.value.pending.map((p) => p.id))
  }

  /** Είσοδος: αν η συσκευή είχε παιχνίδι άλλου συμμετέχοντα, σβήνεται (βλ. πάνω). Η Έξοδος δεν καλεί αυτό. */
  function forgetOthers(id: string | null): void {
    const owner = readKey(OWNER_KEY)
    if (owner && owner !== id) writeKey(PREFIX + owner, null)
    writeKey(OWNER_KEY, id)
  }

  /** DevPanel «Καθάρισε παιχνίδι»: μόνο το τοπικό (το server state ξαναφορτώνεται). */
  function clearLocal(): void {
    local.value = fresh()
    dev.value = { allLevels: false, allCards: false }
    save()
  }

  /** DevPanel μόνο: παρακάμψεις στη μνήμη (όχι localStorage, ποτέ στον server). */
  const dev = ref({ allLevels: false, allCards: false })
  const levelsOpen = computed(() => (dev.value.allLevels ? 84 : local.value.server?.levels_open ?? 1))
  /** Κάρτες από πακέτα: του server + όσων πακέτων άνοιξαν χωρίς σύνδεση και περιμένουν. */
  const owned = computed(() => union(local.value.server?.cards ?? [], local.value.pending.flatMap((p) => p.cards)))
  /** Γεμάτη συλλογή: δεν έρχονται άλλα πακέτα. */
  const complete = computed(() => owned.value.length >= PACK_CARDS)
  /** Τι έχει καταγράψει σήμερα το παιδί για το αυριανό πακέτο· null αν ο server δεν μίλησε σήμερα. */
  const today = computed(() => (local.value.server?.today?.day === useMealsStore().today ? local.value.server.today : null))
  /** Πότε έρχεται το επόμενο πακέτο (ISO)· null αν ο server δεν το έχει πει ακόμα. */
  const nextPackAt = computed(() => local.value.server?.next_pack_at ?? null)
  const hasServerState = computed(() => local.value.server !== null)

  /** Πακέτα που δεν έχουν ανοίξει και δεν περιμένουν. */
  const unopened = computed<Card[]>(() => {
    const pend = new Set(local.value.pending.map((p) => p.id))
    return useMealsStore().cards.filter((c) => !c.opened && !pend.has(c.id))
  })

  /** Ανεβαίνει κάθε φορά που ο server ανοίγει ένα πακέτο: απάντηση που ζητήθηκε πριν από αυτό είναι παλιά. */
  let opens = 0
  let flight: Promise<void> = Promise.resolve()

  /** GET /game/state + GET /cards. Τα πακέτα που ο server λέει ήδη ανοιγμένα φεύγουν από τα εκκρεμή (έτσι μια
   *  απάντηση που χάθηκε στον δρόμο δεν μετράει ποτέ δύο φορές). false: εκτός σύνδεσης, μένει η τοπική εικόνα.
   *  Ποτέ μαζί με ένα open: μια παλιά απάντηση θα έκρυβε για λίγο τις κάρτες που μόλις βγήκαν. Αν άνοιξε πακέτο στο
   *  μεταξύ, η απάντηση πετιέται και ξαναζητιέται. */
  async function refresh(): Promise<boolean> {
    const who = sub.value
    if (!who) return false
    loading.value = true
    try {
      for (;;) {
        if (flushing.value) await flight
        const at = opens
        const [st, cards] = await Promise.all([getGameState(), listCards()])
        if (sub.value !== who) return false                 // μπήκε άλλος συμμετέχων: η απάντηση δεν είναι δική του
        if (flushing.value || at !== opens) continue
        const meals = useMealsStore()
        // Τα ψεύτικα πακέτα του DevPanel (dev-…) μένουν μέχρι να ανοίξουν· ο server δεν τα ξέρει.
        meals.cards = [...cards, ...meals.cards.filter((c) => c.id.startsWith(DEV_PREFIX) && !c.opened)]
        const stillClosed = new Set(cards.filter((c) => !c.opened).map((c) => c.id))
        patch({ server: { levels_open: st.levels_open, cards: st.cards, today: st.today, next_pack_at: st.next_pack_at }, pending: local.value.pending.filter((p) => stillClosed.has(p.id)) })
        return true
      }
    } catch {
      return false
    } finally {
      loading.value = false
    }
  }

  /** M03: όλα τα πακέτα μπαίνουν ΠΡΩΤΑ στα εκκρεμή (σωσμένα), μετά καλείται το open μία μία. Αν η εφαρμογή κλείσει
   *  στη μέση, οι κάρτες έχουν ήδη μετρήσει μία φορά και το open ξαναδοκιμάζεται στην επόμενη flush(). */
  async function openPacks(packs: Card[]): Promise<void> {
    const have = new Set(local.value.pending.map((p) => p.id))
    // Μόνο όσα είναι ΑΚΟΜΑ κλειστά στην τρέχουσα λίστα (όχι σε ένα παλιό αντίγραφο): κανένα πακέτο δύο φορές.
    const closed = new Set(useMealsStore().cards.filter((c) => !c.opened).map((c) => c.id))
    const fresh = packs.filter((d) => !d.opened && closed.has(d.id) && !have.has(d.id)).map((d) => ({ id: d.id, cards: [...d.cards] }))
    if (fresh.length) patch({ pending: [...local.value.pending, ...fresh] })
    await flush()
  }

  /** Στέλνει τα open που περιμένουν. Επιτυχία ή 404 (άγνωστο / ξένο πακέτο): φεύγει από τα εκκρεμή. Offline / 5xx: μένει.
   *  Όσο τρέχει, δεύτερη κλήση περιμένει την ίδια· πακέτο που μπαίνει στο μεταξύ στέλνεται στον ίδιο γύρο. */
  async function flush(): Promise<void> {
    if (flushing.value) return flight
    if (!local.value.pending.length || !sub.value) return
    flushing.value = true
    let done = 0
    flight = send().then((n) => { done = n }).finally(() => { flushing.value = false })
    await flight
    if (done) await refresh()
  }

  async function send(): Promise<number> {
    const who = sub.value
    const tried = new Set<string>()
    let done = 0
    for (;;) {
      const p = local.value.pending.find((x) => !tried.has(x.id))
      if (!p) return done
      tried.add(p.id)
      let counted = true
      try {
        // DevPanel: ψεύτικα πακέτα (dev-…) δεν φεύγουν ποτέ προς τον server.
        if (!p.id.startsWith(DEV_PREFIX)) await openCard(p.id)
      } catch (e) {
        if (!(e instanceof ApiError && e.status === 404)) return done
        counted = false                                     // άγνωστο / ξένο πακέτο: δεν μετράει
      }
      if (sub.value !== who) return 0                       // έξοδος ή άλλος συμμετέχων στη μέση
      done++
      opens++
      const meals = useMealsStore()
      meals.cards = meals.cards.map((c) => (c.id === p.id ? { ...c, opened: true } : c))
      const srv = local.value.server ?? { levels_open: 1, cards: [], today: null }
      // Ο server το μετράει πια: περνά από τα εκκρεμή στο σύνολο (μέχρι το refresh να φέρει την ακριβή τιμή).
      patch({ pending: local.value.pending.filter((x) => x.id !== p.id), server: { ...srv, cards: union(srv.cards, counted ? p.cards : []) } })
    }
  }

  // ---- τοπική κατάσταση ----
  function setDeck(deck: string[]): void { patch({ deck }) }
  function setMute(mute: boolean): void { patch({ mute }) }
  /** Νίκη: κρατά τα περισσότερα καπάκια που πήρε ποτέ η πίστα (0–3). Τίποτα δεν αφαιρείται ποτέ. */
  function recordWin(level: number, lids: number): void {
    const k = String(level)
    const best = Math.max(local.value.lids[k] ?? 0, Math.max(0, Math.min(3, lids)))
    const losses = { ...local.value.losses }
    delete losses[k]
    patch({ lids: { ...local.value.lids, [k]: best }, losses })
  }
  function recordLoss(level: number): void {
    const k = String(level)
    patch({ losses: { ...local.value.losses, [k]: (local.value.losses[k] ?? 0) + 1 } })
  }
  function resetLosses(level: number): void {
    const losses = { ...local.value.losses }
    delete losses[String(level)]
    patch({ losses })
  }
  function markAnnounced(n: number): void { patch({ announced: n }) }

  return { sub, local, flushing, loading, levelsOpen, owned, complete, today, nextPackAt, hasServerState, unopened, useParticipant, forgetOthers, clearLocal,
    refresh, openPacks, flush, setDeck, setMute, recordWin, recordLoss, resetLosses, markAnnounced, dev }
})
