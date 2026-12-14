# GDPR compliance

> Status: outline -- Ethics Board submission document.

## 1. Controller and processors

## 2. Lawful basis

## 3. Categories of data

> Corrected on 4 December 2026 to match the database schema (`backend/app/db/models/`). Height, weight and activity
> level are **not** collected; there is no game state yet (cards only).

| Category | Stored? | Retention |
|---|---|---|
| Access key (HMAC, not reversible) | yes | duration of the study |
| Pseudonymised profile: sex, age in years at enrolment, enrolment date, study arm, chosen avatar | yes | duration of the study |
| Meal entries (confirmed food items and portions, meal slot, day) | yes | duration of the study |
| Daily feedback records (rule-engine output, messages shown; Krikri text that passed the validator, even if not shown) | yes | duration of the study |
| Cards (day, rule, tier, opened) | yes | duration of the study |
| Audit log (see `docs/api.md` and `docs/dpia.md`) | yes | duration of the study |
| **Meal photographs** | **no -- never written to disk** | n/a |
| Free text typed by the child | **no** | n/a |

## 4. Data minimisation

## 5. Data-subject rights and how they are exercised

## 6. Security measures

## 7. International transfers

None. All processing is on-premise.

## 8. Related documents

`docs/dpia.md`, `docs/ephemeral-processing.md`, `docs/content-safety.md`.

## Αλλαγές 12–13/11/2026 (ΠΡΟΣΧΕΔΙΟ, προς έγκριση)

Νέες κατηγορίες και επεξεργασίες του backend. Νομική βάση: της ενότητας 2 (δεν έχει συμπληρωθεί ακόμα· εδώ δεν
εισάγεται καινούργια). Διατήρηση: «duration of the study», όπως οι υπόλοιπες κατηγορίες της ενότητας 3.
Αναλυτικά (σκοπός, σημεία προς έγκριση): `docs/dpia.md`, ίδια ενότητα.

| Κατηγορία | Αποθηκεύεται; | Σκοπός | Διατήρηση | Πρόσβαση |
|---|---|---|---|---|
| Κλειδί idempotency γεύματος (`client_meal_id`, τυχαίο UUID της συσκευής) | ναι | Αποφυγή διπλής αποθήκευσης γεύματος | όπως τα υπόλοιπα δεδομένα της μελέτης | ερευνητική ομάδα |
| Τρόπος ολοκλήρωσης ημέρας (`completed_by`: `child` / `auto`) | ναι | Διάκριση δήλωσης παιδιού από αυτόματη σήμανση | όπως τα υπόλοιπα δεδομένα της μελέτης | ερευνητική ομάδα |
| Άρνηση πρόσβασης μετά το τέλος της μελέτης (audit `login_denied_study_ended`) | ναι, στο audit log | Τεκμηρίωση λήξης πρόσβασης | όπως το audit log | ερευνητική ομάδα |
| Χρονολόγιο alerts (`alert_events`: γεγονός, καταστάσεις, χρόνος· χωρίς κείμενο) | ναι, append-only | Ιχνηλασιμότητα χειρισμού alerts ασφάλειας | όπως τα υπόλοιπα δεδομένα της μελέτης | ερευνητής / εφημερεύων (κονσόλα) |
| Μήνυμα του παιδιού προς την ομάδα (`help_messages`, 2026-12-14): **ελεύθερο κείμενο του παιδιού**, μόνο μετά από μήνυμα υποστήριξης υψηλού κινδύνου | ναι | Το παιδί ζητά βοήθεια από την ερευνητική ομάδα χωρίς τηλέφωνο | μέχρι την ανάκληση συγκατάθεσης ή το τέλος της μελέτης **[*DPIA: να οριστεί]** | ερευνητής / εφημερεύων, μόνο στη σελίδα του alert (audit `help_messages_viewed`)· ποτέ σε email ή audit. Θέλει αξιολόγηση στη DPIA πριν ενεργοποιηθεί (`docs/admin_console.md` §7) |
| Αναγνωσμένα alerts ανά λογαριασμό (`alert_reads`) | ναι | Οργάνωση εργασίας της κονσόλας (αναγνωσμένο / μη αναγνωσμένο) | όπως τα υπόλοιπα | ερευνητής / εφημερεύων (κονσόλα) |
| Εκτελέσεις εργασιών (`job_runs`) | ναι | Λειτουργικός έλεγχος· χωρίς κωδικό συμμετέχοντα | όπως τα υπόλοιπα δεδομένα της μελέτης | ερευνητής (κονσόλα) |
| Έξοδος μοντέλου αναγνώρισης (τυχαίο `analysis_id`, ετικέτες χωρίς σκορ, `food_id`, έκδοση μοντέλου· για κείμενο μόνο πλήθη και `food_id`) | ναι, στο audit log, **χωρίς κωδικό συμμετέχοντα**, και για αναλύσεις που δεν επιβεβαιώθηκαν | Αξιολόγηση του μοντέλου | όπως το audit log | μόνο ο Κύριος Ερευνητής, μέσω εξαγωγής |
| Έκβαση προτάσεων (`suggestion_outcome`: ανά τρόφιμο accepted / portion_changed / alternative_chosen / removed / added) | ναι, στο audit log, με κωδικό συμμετέχοντα, μόνο για επιβεβαιωμένο γεύμα | Αξιολόγηση του μοντέλου | όπως το audit log | μόνο ο Κύριος Ερευνητής, μέσω εξαγωγής |
| Λίστα συμμετεχόντων στην κονσόλα (`GET /admin/participants`) | καμία νέα αποθήκευση | Διαχείριση της μελέτης | — | ερευνητής, μόνο ρόλος pi (κονσόλα: κλειδί προσωπικού + TOTP, VPN· `docs/admin_console.md`) |

Οι φωτογραφίες εξακολουθούν να μην αποθηκεύονται· ούτε το ελεύθερο κείμενο του παιδιού.
