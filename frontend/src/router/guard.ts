/**
 * Φύλακας διαδρομών, χωρίς router και browser (ώστε να ελέγχεται σε tests). Χωρίς token → S02. Με token και χωρίς
 * onboarding → S03. Συνδεδεμένος στο /login → S04 ή S03. Οι δημόσιες (meta.public) ανοίγουν πάντα.
 * study_ended (S19) και ομάδα ελέγχου (S21) δεν ελέγχονται εδώ: τα αποφασίζει ο server σε κάθε αίτημα (api/client.ts).
 */
export type GuardTarget = { name?: string | symbol | null; meta: { public?: boolean } }
export type GuardAuth = { isLoggedIn: boolean; onboarded: boolean }
export type GuardResult = true | { name: 'login' | 'onboarding' | 'today' }

export function authGuard(to: GuardTarget, auth: GuardAuth): GuardResult {
  if (to.name === 'login' && auth.isLoggedIn) return { name: auth.onboarded ? 'today' : 'onboarding' }
  if (to.meta.public) return true
  if (!auth.isLoggedIn) return { name: 'login' }
  if (!auth.onboarded && to.name !== 'onboarding') return { name: 'onboarding' }
  return true
}
