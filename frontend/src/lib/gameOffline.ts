// Fridge Fight εκτός σύνδεσης: στην πρώτη επίσκεψη στην πόρτα (/cards) ζητά από τον service worker να αποθηκεύσει τα
// αρχεία του παιχνιδιού (chunks, atlas, SVG κόσμων). ΟΧΙ στην εγκατάσταση: παιδί που δεν ανοίγει το παιχνίδι δεν τα
// κατεβάζει ποτέ. Η λίστα γράφεται στο build (vite.config.ts → sw.js). Στο dev δεν υπάρχει service worker: δεν κάνει τίποτα.
export const PRECACHE_GAME = 'precache-game'

export function precacheGame(): void {
  if (typeof navigator === 'undefined' || !navigator.serviceWorker?.ready) return
  void navigator.serviceWorker.ready.then((r) => r.active?.postMessage({ type: PRECACHE_GAME })).catch(() => undefined)
}
