/**
 * Σύντομος, ήπιος ήχος ειδοποίησης (δύο νότες, ~0,25 s) για απάντηση του Βοηθού όταν το παιδί είναι σε άλλη σελίδα.
 * Web Audio, χωρίς αρχείο ήχου. Αν ο browser δεν επιτρέπει ήχο (χωρίς προηγούμενη κίνηση του χρήστη) ή δεν έχει Web
 * Audio, απλώς δεν ακούγεται τίποτα. Ένα AudioContext για όλη την εφαρμογή.
 */
type Ctor = typeof AudioContext
let ctx: AudioContext | null = null

export function playNotifySound(): void {
  try {
    const AC: Ctor | undefined = window.AudioContext ?? (window as unknown as { webkitAudioContext?: Ctor }).webkitAudioContext
    if (!AC) return
    ctx ??= new AC()
    if (ctx.state === 'suspended') ctx.resume().catch(() => {})
    const t0 = ctx.currentTime
    for (const [i, freq] of [880, 1320].entries()) {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = 'sine'
      osc.frequency.value = freq
      const start = t0 + i * 0.11
      gain.gain.setValueAtTime(0.0001, start)
      gain.gain.exponentialRampToValueAtTime(0.12, start + 0.02)
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.16)
      osc.connect(gain).connect(ctx.destination)
      osc.start(start)
      osc.stop(start + 0.18)
    }
  } catch { /* χωρίς ήχο */ }
}
