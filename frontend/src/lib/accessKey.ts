/**
 * Μορφή κλειδιού πρόσβασης, ίδια με τον server (backend/app/core/security.py): 12 χαρακτήρες Crockford base32 (μορφή
 * XXXX-XXXX-XXXX). Κεφαλαία, χωρίς παύλες / κενά, I/L → 1, O → 0. Μόνο έλεγχος μορφής στη συσκευή· ποιος είναι ο
 * κάτοχος το ξέρει μόνο ο server. Το κλειδί δεν αποθηκεύεται πουθενά.
 */
const CROCKFORD = /^[0-9ABCDEFGHJKMNPQRSTVWXYZ]{12}$/

export function normalizeAccessKey(raw: string): string | null {
  if (typeof raw !== 'string' || raw.length > 64) return null
  const s = raw.replace(/[\s-]/g, '').toUpperCase().replace(/[IL]/g, '1').replace(/O/g, '0')
  return CROCKFORD.test(s) ? s : null
}

export const isValidAccessKey = (raw: string): boolean => normalizeAccessKey(raw) !== null
