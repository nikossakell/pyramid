/**
 * Ουρά εκτός σύνδεσης (S04δ / S20α, mockups_delta §7): ΜΟΝΟ επιβεβαιώσεις που χτίστηκαν από την αναζήτηση (source=manual),
 * γιατί κείμενο και φωτογραφία χρειάζονται τον server ούτως ή άλλως. Σε localStorage μένουν μόνο το σώμα του
 * /meals/confirm (κωδικοί τροφίμων, μερίδες ως λέξεις) και τα ονόματα για την ένδειξη «σε αναμονή αποστολής».
 * Ποτέ εικόνα, ποτέ κείμενο του παιδιού. Επανάληψη με το ίδιο client_meal_id (idempotent). 422 / 409 → αφαιρείται με το
 * ήπιο μήνυμα «Αυτή η καταγραφή δεν στάλθηκε. Γράψ' τη ξανά.»
 * Ιδιοκτήτης (owner, ψευδώνυμο id από το JWT): η ουρά μένει μετά από λήξη της σύνδεσης (M09) και στέλνεται μετά την
 * επόμενη είσοδο του ΙΔΙΟΥ συμμετέχοντα· αν μπει άλλος, σβήνεται με toast (claim). Η ρητή Έξοδος τη σβήνει πάντα.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { ApiError, OFFLINE } from '@/api/client'
import { confirmMeal, type ConfirmBody, type MealSlot } from '@/api/meals'
import { useUiStore } from './ui'

export const QUEUE_REJECTED_COPY = 'Αυτή η καταγραφή δεν στάλθηκε. Γράψ’ την ξανά.'

const KEY = 'pyramid.queue.v1'
const OWNER_KEY = 'pyramid.queue.owner'
/** Άλλος συμμετέχων μπήκε στη συσκευή: οι καταγραφές του προηγούμενου σβήνονται [*προς έγκριση]. */
export const QUEUE_OTHER_OWNER_COPY = 'Κάποιες καταγραφές σε αυτή τη συσκευή δεν είχαν σταλεί και αφαιρέθηκαν.'
export type QueuedConfirm = { body: ConfirmBody; names: string[]; groups: string[]; queuedAt: number }

function read(): QueuedConfirm[] {
  try { return JSON.parse(localStorage.getItem(KEY) ?? '[]') } catch { return [] }
}
function write(q: QueuedConfirm[]): void {
  try { q.length ? localStorage.setItem(KEY, JSON.stringify(q)) : localStorage.removeItem(KEY) } catch { /* ignore */ }
}

export const useQueueStore = defineStore('queue', () => {
  const entries = ref<QueuedConfirm[]>(read())
  const owner = ref<string | null>((() => { try { return localStorage.getItem(OWNER_KEY) } catch { return null } })())
  const flushing = ref(false)
  const rejectedCount = ref(0)                     // για το toast μετά την επανασύνδεση
  const sentCount = ref(0)

  const pending = computed(() => entries.value.map((e) => ({ id: e.body.client_meal_id, slot: e.body.meal_slot as MealSlot, names: e.names, day: e.body.eaten_on })))

  function enqueue(entry: Omit<QueuedConfirm, 'queuedAt'>): void {
    entries.value = [...entries.value, { ...entry, queuedAt: Date.now() }]
    write(entries.value)
  }

  /** Στέλνει ό,τι περιμένει, με τη σειρά. Επιστρέφει {sent, rejected}· για κάθε απορριφθείσα (422 / 409) ένα ήπιο toast.
   *  Σταματά στο πρώτο άλλο σφάλμα (offline, 5xx, 401/403) και κρατά ό,τι έμεινε. */
  async function flush(): Promise<{ sent: number; rejected: number }> {
    if (flushing.value || !navigator.onLine) return { sent: 0, rejected: 0 }
    flushing.value = true
    let sent = 0, rejected = 0
    try {
      for (const e of [...entries.value]) {
        try {
          await confirmMeal(e.body)
          sent++
        } catch (err) {
          if (err instanceof ApiError && (err.status === 422 || err.status === 409)) rejected++
          else break                                                   // offline, 5xx, 401/403: μένει
        }
        entries.value = entries.value.filter((x) => x !== e)
        write(entries.value)
      }
    } finally {
      flushing.value = false
    }
    sentCount.value += sent
    rejectedCount.value += rejected
    for (let i = 0; i < rejected; i++) useUiStore().toast(QUEUE_REJECTED_COPY, 'info')
    return { sent, rejected }
  }

  /** Καταγραφή που δεν στάλθηκε ποτέ: φεύγει μόνο από τη συσκευή (ο server δεν την ξέρει). Δεν υπάρχει ουρά διαγραφών. */
  function remove(clientMealId: string): void {
    entries.value = entries.value.filter((e) => e.body.client_meal_id !== clientMealId)
    write(entries.value)
  }

  function setOwner(id: string | null): void {
    owner.value = id
    try { id ? localStorage.setItem(OWNER_KEY, id) : localStorage.removeItem(OWNER_KEY) } catch { /* ignore */ }
  }

  /** Μετά την είσοδο: η ουρά ανήκει σε αυτόν τον συμμετέχοντα. Αν ανήκε σε άλλον, σβήνεται (toast). Επιστρέφει πόσες
   *  σβήστηκαν. Ουρά χωρίς γνωστό ιδιοκτήτη (πριν από αυτή την αλλαγή) περνά στον τωρινό. */
  function claim(id: string | null): number {
    let dropped = 0
    if (id && owner.value && owner.value !== id && entries.value.length) {
      dropped = entries.value.length
      entries.value = []
      write([])
      useUiStore().toast(QUEUE_OTHER_OWNER_COPY, 'info')
    }
    setOwner(id)
    return dropped
  }

  function clear(): void {
    entries.value = []
    write([])
    setOwner(null)
  }

  return { entries, owner, pending, flushing, rejectedCount, sentCount, enqueue, flush, remove, claim, clear }
})
