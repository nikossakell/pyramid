/**
 * Συνεδρία: JWT σε localStorage (η PWA δεν πρέπει να ζητά το κλειδί σε κάθε άνοιγμα· ο server το ακυρώνει με
 * token_version). Το κλειδί πρόσβασης ΔΕΝ αποθηκεύεται ποτέ. Ακολουθεί και ένα σημάδι «έγινε onboarding».
 * Έξοδος: σβήνει token, cache και ουρά. Λήξη (401, M09): σβήνει token και cache, ΚΡΑΤΑ την ουρά για την επόμενη
 * είσοδο του ίδιου συμμετέχοντα (queue.claim). Ο συμμετέχων αναγνωρίζεται από το `sub` του JWT (lib/jwt.ts).
 * Άλλο παιδί στην ίδια συσκευή (π.χ. αδέρφια, 2026-12-14): με την Έξοδο, και με κάθε είσοδο συμμετέχοντα διαφορετικού
 * από τον προηγούμενο (`sub`, και μετά από λήξη ή ανανέωση: queue.owner), σβήνει η μνήμη του προηγούμενου: συνομιλία
 * του Βοηθού, προφίλ και «αγαπημένο φαγητό», πρόχειρη καταγραφή (forgetChild).
 * Ανάκληση συγκατάθεσης (POST /me/withdraw, Απόφαση 2026-12-13): μετά το 204 σβήνει ΟΛΑ τα δεδομένα της συσκευής
 * (κάθε κλειδί `pyramid.*` του localStorage: token, ουρά, cache, προτιμήσεις, σημάδια) και τη μνήμη των stores.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import * as authApi from '@/api/auth'
import { withdraw as withdrawApi } from '@/api/me'
import { useChatStore } from '@/stores/chat'
import { useMeStore } from '@/stores/me'
import { useMealsStore } from '@/stores/meals'
import { useLogStore } from '@/stores/log'
import { useQueueStore } from '@/stores/queue'
import { subjectOf } from '@/lib/jwt'

const TOKEN_KEY = 'pyramid.token'
const EXPIRES_KEY = 'pyramid.token_expires_at'
const ONBOARDED_KEY = 'pyramid.onboarded'

function read(key: string): string | null {
  try { return localStorage.getItem(key) } catch { return null }
}
/** Σβήνει κάθε κλειδί `pyramid.*` του localStorage. */
export function wipeDeviceData(): void {
  try {
    const keys: string[] = []
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i)
      if (k && k.startsWith('pyramid.')) keys.push(k)
    }
    for (const k of keys) localStorage.removeItem(k)
  } catch { /* private mode */ }
}

function write(key: string, value: string | null): void {
  try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value) } catch { /* private mode */ }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(read(TOKEN_KEY))
  const expiresAt = ref<number | null>(Number(read(EXPIRES_KEY)) || null)
  const onboarded = ref(read(ONBOARDED_KEY) === '1')
  const sessionExpired = ref(false)         // M09

  const isLoggedIn = computed(() => !!token.value && (expiresAt.value === null || expiresAt.value > Date.now()))
  if (token.value) useQueueStore().claim(subjectOf(token.value))      // συνεδρία από πριν: η ουρά είναι δική της

  /** Κλειδί παιδιού → συνεδρία. Κλειδί προσωπικού → επιστρέφει το βήμα κωδικού και ΔΕΝ αγγίζει τη συνεδρία του παιδιού. */
  async function login(accessKey: string): Promise<authApi.MfaChallenge | void> {
    const res = await authApi.login(accessKey.trim())
    if ('mfa_required' in res) return res                       // MfaChallenge
    const sub = subjectOf(res.access_token)
    const queue = useQueueStore()
    if (!sub || queue.owner !== sub) forgetChild()      // άλλο παιδί από το προηγούμενο (ή άγνωστο): καθαρή μνήμη
    token.value = res.access_token
    expiresAt.value = Date.now() + res.expires_in * 1000
    sessionExpired.value = false
    write(TOKEN_KEY, token.value)
    write(EXPIRES_KEY, String(expiresAt.value))
    queue.claim(sub)                                    // άλλος συμμετέχων: η ουρά του προηγούμενου σβήνεται
  }

  /** Μνήμη του παιδιού στη συσκευή που δεν είναι η συνεδρία: συνομιλία, προφίλ, πρόχειρη καταγραφή. */
  function forgetChild(): void {
    useChatStore().reset()
    useMeStore().clear()
    useLogStore().start()
  }

  function dropSession(): void {
    token.value = null
    expiresAt.value = null
    write(TOKEN_KEY, null)
    write(EXPIRES_KEY, null)
    useMealsStore().clear()                 // τα αποθηκευμένα του S04δ φεύγουν μαζί με τη συνεδρία
  }

  function logout(): void {
    dropSession()
    useQueueStore().clear()
    forgetChild()
  }

  /** 401 με token: η σύνδεση έληξε ή ανακλήθηκε → M09, μετά είσοδος. Η ουρά μένει (βλ. πάνω). */
  function expire(): void {
    if (!token.value) return
    dropSession()
    sessionExpired.value = true
  }

  /** Ανάκληση: στέλνει το κλειδί (μόνο με σύνδεση)· σφάλματα (403 key_mismatch, 429, offline) περνούν στον καλούντα
   *  και τίποτα δεν σβήνεται. Επιτυχία: έξοδος και καθάρισμα όλων των δεδομένων της συσκευής. */
  async function withdraw(accessKey: string): Promise<void> {
    await withdrawApi(accessKey.trim())
    logout()
    onboarded.value = false
    sessionExpired.value = false
    wipeDeviceData()
  }

  function markOnboarded(): void {
    onboarded.value = true
    write(ONBOARDED_KEY, '1')
  }

  return { token, isLoggedIn, onboarded, sessionExpired, login, logout, expire, withdraw, markOnboarded }
})
