/**
 * Κείμενα της κονσόλας ερευνητών (A01–A06), όλα [*προς έγκριση]. Οι ετικέτες κατηγοριών είναι [*SOP] (ίδια ids με το
 * data/risk_lexicon.json· άγνωστη κατηγορία, π.χ. χειροκίνητο alert, φαίνεται όπως είναι).
 * Είναι εδώ και ΟΧΙ στο lib/copy.ts ώστε να φορτώνονται μόνο με το chunk της κονσόλας: η εφαρμογή του παιδιού δεν
 * έχει κανένα ίχνος της κονσόλας (Απόφαση 2026-12-13). Τα κείμενα του βήματος κωδικού στο S02 είναι στο lib/copy.ts.
 */
export type Role = 'pi' | 'oncall'

export const CONSOLE_TITLE = 'PYRAMID · Κονσόλα ερευνητών'
export const NAV = {
  alerts: 'Ειδοποιήσεις',
  system: 'Κατάσταση συστήματος',
  withdrawals: 'Ανακλήσεις',
  logout: 'Έξοδος',
} as const

export const ROLE_LABEL: Record<string, string> = { pi: 'Υπεύθυνος/η έρευνας', oncall: 'Εφημερία', system: 'Σύστημα' }
export const SEVERITY_LABEL: Record<string, string> = { high: 'Υψηλή', medium: 'Μεσαία' }
export const STATUS_LABEL: Record<string, string> = { new: 'Νέα', in_progress: 'Σε εξέλιξη', closed: 'Κλειστή' }
export const SOURCE_LABEL: Record<string, string> = { auto: 'Αυτόματη', manual: 'Χειροκίνητη' }
export const EVENT_LABEL: Record<string, string> = {
  created: 'Δημιουργία', status_changed: 'Αλλαγή κατάστασης', note_updated: 'Σημείωση',
  repeat_signal: 'Νέο σήμα', escalated: 'Κλιμάκωση', help_message: 'Μήνυμα του παιδιού',
}
/** [*SOP] Ετικέτες κατηγοριών κινδύνου (data/risk_lexicon.json). */
export const CATEGORY_LABEL: Record<string, string> = {
  self_harm: 'Αυτοτραυματισμός [*SOP]',
  purging: 'Εμετός / καθαρτικά [*SOP]',
  food_restriction: 'Περιορισμός φαγητού [*SOP]',
  body_distress: 'Δυσφορία για το σώμα [*SOP]',
  weight_control: 'Έλεγχος βάρους [*SOP]',
}
export const categoryLabel = (id: string): string => CATEGORY_LABEL[id] ?? id

export const SESSION_WARNING = (minutes: number): string =>
  `Η σύνδεση λήγει σε ${minutes === 1 ? 'ένα λεπτό' : `${minutes} λεπτά`}. Μετά θα χρειαστεί νέα είσοδος με κλειδί και κωδικό.`
export const LOAD_ERROR = 'Δεν ήταν δυνατή η φόρτωση. Δοκιμάστε ξανά.'
export const FORBIDDEN = 'Ο ρόλος σας δεν έχει πρόσβαση σε αυτή την ενέργεια.'

// A01
export const ALERTS = {
  title: 'Ειδοποιήσεις',
  all: 'Όλες',
  status: 'Κατάσταση',
  severity: 'Προτεραιότητα',
  category: 'Κατηγορία',
  code: 'Κωδικός συμμετέχοντα',
  source: 'Πηγή',
  created: 'Δημιουργία',
  blocks: 'Κρατά την ανατροφοδότηση',
  yes: 'Ναι',
  no: 'Όχι',
  withdrawn: '(ανάκληση)',
  empty: 'Δεν υπάρχουν ειδοποιήσεις με αυτά τα φίλτρα.',
  refresh: 'Ανανέωση',
  autoRefresh: 'Ανανεώνεται αυτόματα κάθε 60 δευτερόλεπτα.',
  prev: 'Προηγούμενες',
  next: 'Επόμενες',
  range: (from: number, to: number, total: number) => `${from}–${to} από ${total}`,
  unread: 'Μη αναγνωσμένη',
  unreadCount: (n: number) => n === 1 ? '1 μη αναγνωσμένη' : `${n} μη αναγνωσμένες`,
  message: 'Μήνυμα παιδιού',
}
// A02
export const DETAIL = {
  back: '← Ειδοποιήσεις',
  title: 'Ειδοποίηση',
  timeline: 'Χρονολόγιο',
  note: 'Σημείωση (μία για την ειδοποίηση· χωρίς ονόματα και χωρίς κείμενο του παιδιού)',
  take: 'Ανέλαβα',
  close: 'Κλείσιμο',
  escalate: 'Κλιμάκωση: κράτηση της ανατροφοδότησης',
  escalateHint: 'Μεσαία προτεραιότητα: η ανατροφοδότηση του παιδιού συνεχίζεται, εκτός αν κλιμακωθεί.',
  sop: 'Οδηγίες χειρισμού (SOP) [*SOP: σύνδεσμος]',
  closed: 'Η ειδοποίηση έκλεισε.',
  count: (n: number) => `${n}ο σήμα`,
  notFound: 'Η ειδοποίηση δεν βρέθηκε.',
  markUnread: 'Σήμανση ως μη αναγνωσμένη',
  markedUnread: 'Σημειώθηκε ως μη αναγνωσμένη.',
  messages: 'Μηνύματα του παιδιού προς την ομάδα',
  messagesNote: 'Τα έγραψε το ίδιο το παιδί, μετά από μήνυμα υποστήριξης του Βοηθού. Κάθε άνοιγμα αυτής της σελίδας καταγράφεται. Μην τα αντιγράφετε εκτός κονσόλας. [*SOP: χειρισμός]',
}
// A03
export const SYSTEM = {
  title: 'Κατάσταση συστήματος',
  services: 'Υπηρεσίες',
  jobs: 'Εργασίες (τελευταία εκτέλεση)',
  email: 'Email ειδοποιήσεων',
  emailDisabled: 'Απενεργοποιημένο (ALERT_EMAIL_ENABLED=false)',
  pending: 'Σε αναμονή',
  retrying: 'Σε επανάληψη',
  failed: 'Απέτυχαν',
  risk: 'Αυτόματες ειδοποιήσεις κινδύνου',
  riskOn: 'Ενεργές',
  riskOff: 'Ανενεργές (RISK_AUTO_ALERTS_ENABLED=false)',
  versions: 'Εκδόσεις',
  foods: 'Πίνακας τροφίμων',
  photo: 'Μοντέλα φωτογραφίας',
  noJobs: 'Καμία εκτέλεση ακόμα.',
}
// A06
export const WITHDRAWALS = {
  title: 'Ανακλήσεις συγκατάθεσης',
  at: 'Ημερομηνία',
  empty: 'Δεν υπάρχουν ανακλήσεις.',
  formTitle: 'Χειροκίνητη ανάκληση και διαγραφή',
  formNote: 'Μόνο μετά από αίτημα του παιδιού ή του γονέα προς την ομάδα. Διαγράφονται ο λογαριασμός και όλα τα δεδομένα μελέτης του κωδικού (γεύματα, ημέρες, ανατροφοδότηση, κάρτες, μηνύματα προς την ομάδα). Οι ειδοποιήσεις μένουν, χωρίς κωδικό. Δεν αναιρείται. [*SOP]',
  code: 'Κωδικός συμμετέχοντα',
  codeHint: 'Ο κωδικός όπως στη λίστα συμμετεχόντων (36 χαρακτήρες με παύλες).',
  ack: 'Υπάρχει το αίτημα ανάκλησης και έλεγξα ότι ο κωδικός είναι του σωστού παιδιού.',
  submit: 'Διαγραφή λογαριασμού',
  busy: 'Διαγραφή…',
  confirm: (code: string) => `Οριστική διαγραφή του κωδικού ${code} και όλων των δεδομένων του; Δεν αναιρείται.`,
  done: 'Ο λογαριασμός διαγράφηκε. Καταστρέψτε τώρα την αντιστοίχιση ονόματος ↔ κωδικού και τα έντυπα. [*SOP]',
  notFound: 'Δεν υπάρχει συμμετέχων με αυτόν τον κωδικό.',
  already: 'Αυτός ο κωδικός έχει ήδη ανακαλέσει.',
  failed: 'Η διαγραφή δεν έγινε. Δοκιμάστε ξανά.',
  list: 'Ιστορικό ανακλήσεων',
}

export function formatTime(iso: string): string {
  return new Date(iso).toLocaleString('el-GR', { timeZone: 'Europe/Athens', dateStyle: 'short', timeStyle: 'short' })
}
