/**
 * Στοιχεία του έργου: μενού προφίλ, συνεργαζόμενα πανεπιστήμια, πηγές. Τα χρησιμοποιούν το ProfileMenu, το AppFooter και η
 * σελίδα «Το έργο» (/about), ώστε να λένε παντού το ίδιο. Οι πηγές είναι όσες χρησιμοποιεί πραγματικά η εφαρμογή:
 * data/sources.csv και data/rag_sources.csv (άδειες και εκδόσεις: THIRD_PARTY_LICENSES.md).
 * Λογότυπα: public/partners/ (προέλευση στο DESIGN.md). Εμφανίζονται πάντα σε λευκό φόντο, χωρίς αλλαγές.
 */
export type MenuKey = 'appearance' | 'settings' | 'privacy' | 'about'

export const PROFILE_MENU: readonly { key: MenuKey; label: string; icon: string; to: { name: string; query?: Record<string, string> } }[] = [
  { key: 'appearance', label: 'Εμφάνιση', icon: 'user', to: { name: 'profile', query: { s: 'appearance' } } },
  { key: 'settings', label: 'Ρυθμίσεις', icon: 'settings', to: { name: 'profile', query: { s: 'settings' } } },
  { key: 'privacy', label: 'Απόρρητο & AI', icon: 'shield', to: { name: 'privacy' } },
  { key: 'about', label: 'Το έργο', icon: 'info', to: { name: 'about' } },
]

/** Ποια επιλογή του μενού είναι ανοιχτή τώρα. */
export function menuKeyOf(name: unknown, section: unknown): MenuKey | null {
  if (name === 'privacy' || name === 'about') return name
  if (name === 'profile') return section === 'settings' ? 'settings' : 'appearance'
  return null
}

export const PROJECT_FULL_NAME = 'Privacy-preserving Youth-oriented Reward-based AI Monitoring of Intake and Diet'

export const PARTNERS = [
  { id: 'auth', name: 'Αριστοτέλειο Πανεπιστήμιο Θεσσαλονίκης', logo: '/partners/auth.webp', width: 759, height: 255, url: 'https://www.auth.gr' },
  { id: 'uom', name: 'Πανεπιστήμιο Μακεδονίας', logo: '/partners/uom.webp', width: 639, height: 382, url: 'https://www.uom.gr' },
] as const

export const SOURCES = [
  { short: 'EFSA', name: 'EFSA, Ευρωπαϊκή Αρχή για την Ασφάλεια των Τροφίμων', use: 'Τι κάνει κάθε θρεπτικό συστατικό στο σώμα και πού υπάρχει.', url: 'https://www.efsa.europa.eu' },
  { short: 'Εθνικός Διατροφικός Οδηγός', name: 'Εθνικός Διατροφικός Οδηγός για Βρέφη, Παιδιά και Εφήβους', use: 'Από το Ινστιτούτο Prolepsis για το Υπουργείο Υγείας. Για τις μερίδες.', url: 'http://www.diatrofikoiodigoi.gr' },
  { short: 'Ciqual', name: 'Anses, πίνακας Ciqual 2025', use: 'Τι περιέχουν τα περισσότερα φαγητά της λίστας.', url: 'https://ciqual.anses.fr' },
  { short: 'USDA', name: 'USDA FoodData Central', use: 'Τι περιέχουν άλλα φαγητά και πόσο είναι μια μερίδα.', url: 'https://fdc.nal.usda.gov' },
  { short: 'CoFID', name: 'CoFID, McCance and Widdowson 2021', use: 'Σπανακόπιτα, γεμιστά, παστίτσιο και άλλα πιάτα. Open Government Licence v3.0.', url: 'https://www.gov.uk/government/publications/composition-of-foods-integrated-dataset-cofid' },
] as const
