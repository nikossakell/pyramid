# API

> Status: v1 (Φάση 6). Η πλήρης, εκτελέσιμη αναφορά είναι το Swagger UI στο `/docs` (εκτός production·
> local run: `backend/README.md`; end-to-end check: `make smoke`). Προδιαγραφή: `docs/backend_spec_v1.md` (Τροποποιήσεις 23–40 για όσα
> προστέθηκαν στις 12–14/11/2026· αιτιολόγηση στο `docs/decisions/2026-11-12_backend_gaps.txt`).

Όλα τα endpoints έχουν prefix `/api/v1`. Το παιδί μπαίνει με **κλειδί πρόσβασης** (`POST /auth/login`) και παίρνει
JWT (bearer). Δεν υπάρχει εγγραφή μέσω API: οι συμμετέχοντες δημιουργούνται με `scripts/create_participant.py`.
Καμία απάντηση προς το παιδί δεν περιέχει αριθμητική τιμή θρεπτικού, γραμμαρίων ή ποσοστού (R1).

## Χωρίς token

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Η εφαρμογή και η βάση απαντούν. |
| GET | `/clock` | `{timezone, now, today}`: ζώνη της εφαρμογής (`APP_TIMEZONE`), ώρα του server (UTC, ISO 8601) και η σημερινή ημέρα σε αυτή τη ζώνη (Απόφαση 2026-12-17). Το PWA ορίζει την «ημέρα» με αυτά (όχι με τη ζώνη ή την ώρα της συσκευής), ώστε PWA, backend και βάση να λένε το ίδιο «σήμερα». Η σύνδεση Postgres δουλεύει σε UTC (`timezone=UTC`). |
| POST | `/auth/login` | Κλειδί → JWT. Ίδιο `401` για κάθε αποτυχία· `429` μετά από πολλές αποτυχίες ανά IP, με header `Retry-After` (δευτερόλεπτα)· `403 {"detail": "not_yet_available"}` για την ομάδα ελέγχου πριν το `CONTROL_ACCESS_FROM`· `403 {"study_ended": true}` για την ομάδα παρέμβασης μετά το τέλος της μελέτης. |

Το `403 {"study_ended": true}` έρχεται και σε **κάθε** αίτημα με token, από την επομένη της τελευταίας ημέρας μελέτης
(`enrollment_date + STUDY_DURATION_DAYS − 1`), εκτός αν `POST_STUDY_ACCESS=true`.

## Παιδί (JWT)

| Method | Path | Notes |
|---|---|---|
| GET / PATCH | `/me` | Μόνο `{arm, avatar_id, photo_available, photo_status, favourite_food}`. `photo_status`: `available` / `suspended` / `unavailable` (το PWA δείχνει ίδιο κείμενο για τα δύο τελευταία). Avatar από κλειστή λίστα. `favourite_food` (Απόφαση 2026-12-17, migration 013): `null` ή `{food_id, name_el, food_group, about_el}`. PATCH με `avatar_id` ή/και `favourite_food_id` (κανένα: `422 nothing_to_update`)· άγνωστο ή `null` τρόφιμο: `422 unknown_food`· **μπαίνει μία φορά**: άλλη τιμή όταν έχει ήδη οριστεί → `409 favourite_already_set` (ίδια τιμή: χωρίς σφάλμα). Audit `favourite_food_set {food_id}`. |
| POST | `/me/help-message` | Μήνυμα του παιδιού προς την ερευνητική ομάδα (Απόφαση 2026-12-14, `docs/admin_console.md` §6). `{token, text ≤ 500}`: `token` = το `help_token` ενός μηνύματος υποστήριξης του `/ask`. → `201 {"sent": true}`. `403 invalid_token` (άλλο παιδί, άλλο aud, όχι high)· `404 not_available` (`RISK_AUTO_ALERTS_ENABLED=false`)· `409 already_sent`· `410 expired` (24 ώρες)· `429 help_limit` (`HELP_MESSAGE_MAX_PER_DAY`, 3). Συνδέεται με το ανοιχτό alert της κατηγορίας (ή νέο high), γεγονός `help_message`, email χωρίς κείμενο, audit `help_message_sent {alert_id, chars}`. |
| GET | `/food-groups` | Οι 11 κύριες ομάδες στη σειρά εμφάνισης: `[{code, label_el, shown, sort, description_el, offers_el}]` (`description_el`: τι είναι η ομάδα· `offers_el`: τι δίνει στον οργανισμό· σε λέξεις, για την οθόνη «Κατηγορίες», ΠΡΟΣΧΕΔΙΟ [*διαιτολόγος]). `shown=false`: όχι ως «ομάδα που είχες». `sort`: ακέραια σειρά εμφάνισης από το CSV (δεν είναι τιμή θρεπτικού· η μόνη ακέραια τιμή σε απάντηση προς το παιδί). |
| GET | `/foods/{food_id}/about` | `{food_id, name_el, food_group, about_el}`: τι δίνει το φαγητό, σε λέξεις και μόνο θετικά (ποτέ «βρες κάτι πιο υγιεινό»· χωρίς αριθμούς, R1). Από τα θρεπτικά μιας μεσαίας μερίδας ως προς τις τιμές αναφοράς EFSA 10–16 ετών (`app/services/food_info.py`)· χωρίς ξεχωριστό θρεπτικό: το κείμενο της ομάδας ή μια σταθερή θετική πρόταση. Άγνωστο: `404 unknown_food`. [*διαιτολόγος] |
| GET | `/foods/search?q=&group=` | `[{food_id, name_el, food_group}]`, χωρίς θρεπτικά. Με `group` και χωρίς `q`: τα τρόφιμα της ομάδας, αλφαβητικά (έως 50). Άγνωστη ομάδα: `422 unknown_group`. |
| POST | `/meals/photo` | Raw `image/jpeg` (όχι multipart), ≤ 1 MB, πλευρά ≤ 448 px. Προτάσεις, **τίποτα δεν αποθηκεύεται**. Κάθε απόρριψη: `422 {"rejected": true}`. Αναστολή: `403`· χωρίς φίλτρα: `503 {"photo_unavailable": true}`. |
| POST | `/meals/text` | `{text ≤ 300}` → ίδια μορφή προτάσεων. Τίποτα δεν αποθηκεύεται. Με `RISK_AUTO_ALERTS_ENABLED=true` περνά από τον ίδιο έλεγχο κινδύνου με το `/ask` (`data/risk_lexicon.json`) → audit `risk_signal {category, severity, source}` και, αν χρειάζεται, αυτόματο alert· η απάντηση προς το παιδί δεν αλλάζει. |
| POST | `/meals/confirm` | `{client_meal_id, eaten_on, meal_slot, source, items:[{food_id, portion, ai_suggested}], analysis_id?}` → `{meal_id, eaten_on, meal_slot, food_groups, created}`. Idempotent (βλ. παρακάτω). `portion`: `small` / `medium` / `large`, η επιλογή του παιδιού στο S08 (προεπιλογή του PWA `medium`). Τα γραμμάρια από τη μερίδα (server). **Η μερίδα δεν αλλάζει ποτέ μετά** (Απόφαση 2026-12-10): δεν υπάρχει `PATCH`/`PUT` σε γεύματα. |
| GET | `/meals?from=&to=` | Μόνο τα γεύματα του ίδιου παιδιού: `{meal_id, eaten_on, meal_slot, source, created_at, items:[{item_id, food_id, name_el, portion, food_group, ai_suggested}]}`. Χωρίς γραμμάρια. Τα διαγραμμένα τρόφιμα και γεύματα δεν εμφανίζονται. |
| DELETE | `/meals/{meal_id}` | Soft delete όλου του γεύματος → `204`. **Μόνο αν `eaten_on` == σήμερα** (today-only deletion, Απόφαση 2026-12-10) (`APP_TIMEZONE`, ρολόι του server), αλλιώς `409 {"detail": "meal_locked"}`· και για backdated γεύμα (καταγράφηκε σήμερα για χθες). Ξένο, ανύπαρκτο ή ήδη διαγραμμένο: `404 not_found`. Audit `meal_deleted`. Αν η ημέρα ήταν πλήρης και μένει με < 2 τρόφιμα, γίνεται μη πλήρης (βλ. `/days/{day}/complete`). Χωρίς ρύθμιση (το `ALLOW_MEAL_DELETE` αφαιρέθηκε). |
| DELETE | `/meals/{meal_id}/items/{item_id}` | Soft delete ενός τροφίμου → `200 {"meal_deleted": bool}` (`true`: ήταν το τελευταίο, διαγράφηκε και το γεύμα). Ίδιοι κανόνες: σήμερα μόνο (`409 meal_locked`), αλλιώς `404`· ήδη διαγραμμένο τρόφιμο `404` (όχι `200`). Audit `meal_item_deleted` (`meal_id`, `food_id`, `eaten_on`, `at`, χωρίς κείμενο). Το διαγραμμένο τρόφιμο φεύγει από `/meals`, `/feedback/today`, rule engine και κάρτες· οι γραμμές μένουν στη βάση (`meal_items.deleted_at`, μετάβαση 006). |
| GET | `/days?from=&to=` | `[{day, completed}]` για κάθε ημέρα του εύρους (έως 31, προεπιλογή σήμερα). Με `COMPLETE_DAY_MODE=auto` (προεπιλογή από 2026-12-17) σημειώνει πρώτα πλήρεις τις **περασμένες** ημέρες του εύρους με ≥ `AUTO_COMPLETE_MIN_MEALS` γεύματα (ίδιο με τη νυχτερινή εργασία· η σημερινή ποτέ πριν τελειώσει). |
| POST | `/days/{day}/complete` | Το PWA δεν το χρησιμοποιεί πια (η μέρα κλείνει μόνη της, 2026-12-17)· μένει για scripts και για `COMPLETE_DAY_MODE=declared`. Δήλωση «πλήρης ημέρα» (με τουλάχιστον δύο γεύματα, αλλιώς `422 day_has_too_few_meals`). Διαθέσιμη και με `COMPLETE_DAY_MODE=auto`· υπερισχύει. Πλήρης ημέρα που μετά από διαγραφή (τροφίμου ή γεύματος) μένει με λιγότερα από 2 τρόφιμα γίνεται ξανά μη πλήρης (`GET /days` → `completed: false`, audit `day_reopened {day, n_foods, was, reason}`)· μπορεί να δηλωθεί ξανά. Με ≥ 2 τρόφιμα μένει πλήρης, ακόμα κι αν έμεινε ένα γεύμα. |
| GET | `/feedback/today` | `{messages:[{id, text}], food_groups_today}`· rule engine 7 ημερών + presenter + ασφάλεια. Δεν περιμένει ποτέ το LLM: αν δεν υπάρχει έτοιμο κείμενο Krikri, δίνει το σταθερό κείμενο και η παραγωγή γίνεται στο παρασκήνιο (φαίνεται σε επόμενο GET). Με ανοιχτό safety alert: κανένα μήνυμα. `food_groups_today`: μόνο ομάδες με `shown=true`, στη σειρά εμφάνισης. |
| GET | `/cards` | Πακέτα του παιδιού: `[{id, day, opened, cards}]` (Fridge Fight, 2026-12-25). Ένα πακέτο για κάθε ημέρα, για την ημέρα `day`. `cards`: το `id` μίας καινούριας κάρτας ή κενή λίστα = άδειο πακέτο («Έλα πάλι αύριο»). Όταν το παιδί έχει όλες τις κάρτες, δεν έρχονται άλλα πακέτα. Κανόνας `PACK-01` (`card_rules` 0.4), προς έγκριση παιδιάτρου. Ποτέ `reason` (κείμενο έρευνας). Οι παλιές ρίψεις (`C-*`) δεν επιστρέφονται. Αν πέρασε η `CARD_PACK_HOUR` και η νυχτερινή εργασία δεν έτρεξε, το GET φτιάχνει το χθεσινό πακέτο (μία φορά, ίδια πιθανότητα). |
| POST | `/cards/{id}/open` | Ξένο πακέτο `404`. Δεύτερο άνοιγμα: καμία αλλαγή (η κάρτα μετρά μία φορά). Το μόνο αίτημα που στέλνει το παιχνίδι. |
| GET | `/game/state` | `{levels_open, cards:[id, …], today:{day, meals, groups}, next_pack_at}`, υπολογίζονται σε κάθε αίτημα, τίποτα δεν αποθηκεύεται. `levels_open` = 1 χωρίς καταγραφή, αλλιώς `min(84, ημέρες_καταγραφής + 2)`· ημέρες καταγραφής = διαφορετικές ημέρες (έως και σήμερα, `APP_TIMEZONE`) με τουλάχιστον ένα γεύμα που δεν διαγράφηκε. `cards`: κάρτες από **ανοιγμένα** πακέτα, η καθεμία μία φορά· οι τρεις αρχικές δεν περιλαμβάνονται, τις προσθέτει το παιχνίδι. `today`: γεύματα (έως 4) και ομάδες τροφίμων (έως 5) που μετρούν για το αυριανό πακέτο· κανένα θρεπτικό. `next_pack_at` (UTC): η επόμενη `CARD_PACK_HOUR` (03:00, `APP_TIMEZONE`), για το «Νέο πακέτο σε: …». Ίδια πρόσβαση με το `/cards` (token παιδιού, `403 study_ended`). Το παιχνίδι δεν στέλνει τίποτα πίσω: ούτε χρόνο, νίκες, ήττες ή τράπουλες. |
| POST | `/ask` | Βοηθός (S13), `{question ≤ 300}` → `{kind, text, sources?, helplines?, suggestions?, help_token?}`. `helplines` (μόνο στο `support`): 1056, 116111, 11525, 166 (ΕΚΑΒ, από 2026-12-22) και, με αυτοτραυματισμό, 1018 πρώτο· ποτέ 112 (Απόφαση 14). `help_token`: μόνο σε `support` κατηγορίας high και με `RISK_AUTO_ALERTS_ENABLED=true` (24 ώρες, μία χρήση, για το `POST /me/help-message`). `parts` (μόνο στο `answer`, 2026-12-17): το ίδιο κείμενο σε μηνύματα συζήτησης (ολόκληρες προτάσεις, έως 2 / 320 χαρακτήρες το καθένα, `" ".join(parts) == text`)· το PWA τα δείχνει ένα-ένα με «πληκτρολογεί…», και νέα ερώτηση διακόπτει τη ροή («Πες μου τα υπόλοιπα» από τη μνήμη). Η απάντηση ελέγχεται ολόκληρη: έως 900 χαρακτήρες / 8 προτάσεις· αν περνά μόνο το μήκος, κρατιούνται οι πρώτες ολόκληρες προτάσεις, αλλιώς δεύτερη κλήση με οδηγία για μικρότερη απάντηση. `kind: clarify` (2026-12-17): η ερώτηση δεν έγινε κατανοητή (ασαφής, πολύ σύντομη ή χωρίς πηγή) → ζητά να γραφτεί αλλιώς, με `suggestions`. Πριν από την αναζήτηση η ερώτηση περνά από `ai_pipeline/rag/query_understanding.py` (greeklish, ορθογραφικά λάθη, «Τι έχουν οι φακές» → ερώτηση για θρεπτικά συστατικά)· audit `query_rule`, `query_clear`, `greeklish`, `rewritten_used`. Ο έλεγχος κινδύνου (`support` / `sensitive`) διαβάζει το `data/risk_lexicon.json` (ρίζες λέξεων, κλίσεις, greeklish, φωνητική αντιστοίχιση για ορθογραφικά λάθη)· με `RISK_AUTO_ALERTS_ENABLED=true` γράφει και `risk_signal` / αυτόματο alert (βλ. `/meals/text`). Με `ASK_ENABLED=false`: `501`. `429 ask_limit` μετά το ημερήσιο όριο· `503 {"ask_busy": true}` / `503 {"ask_unavailable": true}`. |

### Προτάσεις (`/meals/photo`, `/meals/text`)

```json
{"analysis_id": "3f2b8a1c-9d4e-4f6a-8b7c-1a2b3c4d5e6f",
 "suggestions": [{"food_id": "lentils", "name_el": "Φακές", "confidence_word": "σίγουρο",
                  "alternatives": [{"food_id": "bean_soup", "name_el": "Φασολάδα"}],
                  "portion": null, "components": null}],
 "needs_confirmation": true}
```

- `analysis_id`: νέο σε κάθε ανάλυση. Ο client το στέλνει στο `/meals/confirm` αν το γεύμα προέκυψε από αυτές τις
  προτάσεις (προαιρετικό· δεν αλλάζει το γεύμα, δεν μετρά στο idempotency). Μόνο για την αξιολόγηση του μοντέλου.
- `food_id: null`: το τρόφιμο δεν βρέθηκε στον πίνακα· το παιδί διαλέγει από τα `alternatives` ή ψάχνει.
- `alternatives` (0–3): χωρίς σκορ. `confidence_word`: μόνο «σίγουρο» / «ίσως», ποτέ ποσοστό.
- `portion`: πάντα `null` σήμερα (δεν υπάρχει μοντέλο μερίδας). `components`: `null`, εκτός αν
  `OLIVEGEMMA_INGREDIENTS=true` (ΠΡΟΣΧΕΔΙΟ, ανοιχτή απόφαση διαιτολόγου): τότε έως 10 λέξεις στα αγγλικά, υλικά
  συνταγής κατά το μοντέλο, ΟΧΙ επιβεβαιωμένα από τη φωτογραφία, ποτέ ποσότητες.
- `503 {"photo_unavailable": true}`: δεν υπάρχει ρυθμισμένη διαδρομή φωτογραφίας ή το μοντέλο δεν φόρτωσε.
  `503 {"photo_busy": true}`: η ουρά του μοντέλου είναι γεμάτη· ο client ξαναδοκιμάζει. Καμία από τις δύο δεν είναι
  απόρριψη και δεν μετρά στην αναστολή.

### Idempotency του `/meals/confirm`

Ο client φτιάχνει ένα `client_meal_id` (UUID) ανά γεύμα και το ξαναστέλνει όπως είναι αν δεν πάρει απάντηση (ουρά
offline).

| Περίπτωση | Απάντηση |
|---|---|
| Νέο `client_meal_id` | `201`, `created: true` |
| Ίδιο `client_meal_id`, ίδιο σώμα | `200`, το υπάρχον γεύμα, `created: false` (και αν πέρασε το παράθυρο ημερομηνίας) |
| Ίδιο `client_meal_id`, άλλο σώμα, ή το γεύμα (ή τρόφιμό του) διαγράφηκε | `409 {"detail": "client_meal_id_conflict"}` |

### `503` και τι δείχνει το PWA

Το `api/client.ts` κανονικοποιεί κάθε `503` σε ένα `detail` και το `lib/serviceMessages.ts` δίνει ένα ουδέτερο κείμενο:

| Σώμα του server | `detail` στον client | Κείμενο (`lib/copy.ts`, προς έγκριση) |
|---|---|---|
| `{"photo_unavailable": true}` | `photo_unavailable` | «Η φωτογραφία δεν είναι διαθέσιμη τώρα. Γράψε ή ψάξε τι έφαγες.» |
| `{"photo_busy": true}` | `photo_busy` | «Η φωτογραφία αργεί λίγο τώρα…» |
| `{"foods_unavailable": true}` | `foods_unavailable` | «Η καταγραφή δεν είναι διαθέσιμη αυτή τη στιγμή. Δοκίμασε ξανά σε λίγο.» |
| `{"ask_busy": true}` | `ask_busy` | «Ο βοηθός απαντά σε κάποιον άλλον…» |
| οτιδήποτε άλλο (π.χ. `{"ask_unavailable": true}`) | `service_unavailable` | γενικό· στον Βοηθό «Ο βοηθός δεν είναι διαθέσιμος…» |

## Κονσόλα ερευνητών (`/admin/*`, Απόφαση 2026-12-13, `docs/admin_console.md`)

**Είσοδος σε δύο βήματα, μόνο από τα δίκτυα `ADMIN_ALLOWED_CIDRS`** (VPN του ΑΠΘ· Nginx `allow/deny` και ξανά ο backend):

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/login` | Το ίδιο endpoint με το παιδί. Κλειδί **προσωπικού** (28 χαρακτήρες, `scripts/staff.py`) από επιτρεπόμενο δίκτυο → `{"mfa_required": true, "mfa_token", "expires_in": 300}` (JWT `aud=staff_mfa`, μίας χρήσης, 5 λεπτά). Από άλλο δίκτυο, ανενεργός ή κλειδωμένος λογαριασμός, ή χωρίς `STAFF_TOTP_KEY`: **το ίδιο `401`** με ένα λάθος κλειδί (audit `staff_login_denied {staff_id, reason}`). |
| POST | `/auth/staff/totp` | `{mfa_token, code}` → `{access_token, token_type, expires_in, role}` (JWT `aud=admin`, `sub`=staff_id, `ADMIN_TOKEN_TTL_MINUTES`, προεπιλογή 30). Κωδικός TOTP 6 ψηφίων, ±1 βήμα 30 s, κάθε βήμα μία φορά. `401 invalid_code` (λάθος κωδικός)· `401 mfa_expired` (έληξε, ήδη χρησιμοποιημένο, άλλο δίκτυο, ανενεργός)· `429 staff_locked` + `Retry-After` μετά από `STAFF_TOTP_MAX_FAILURES` (5) λάθη → κλείδωμα `STAFF_LOCK_MINUTES` (15). |

Τα tokens δεν ανταλλάσσονται: token παιδιού (χωρίς `aud`) στο `/admin/*` → `401`· token κονσόλας στα endpoints του
παιδιού → `401`. Ο ρόλος διαβάζεται από τη βάση σε κάθε αίτημα (ο ρόλος του token είναι μόνο για το UI). Αίτημα από
δίκτυο εκτός `ADMIN_ALLOWED_CIDRS` → `403 forbidden`· ρόλος χωρίς δικαίωμα → `403 forbidden_role`. Κάθε ενέργεια
γράφει το `staff_id` στο payload του `audit_log` (`participant_id` NULL για τα γεγονότα εισόδου).

| Method | Path | Ρόλος | Notes |
|---|---|---|---|
| GET | `/admin/me` | pi, oncall | `{label, role}`. |
| GET | `/admin/alerts?status=&severity=&category=&limit=&offset=` | pi, oncall | Νεότερα πρώτα. `[{id, participant_id, kind, category, severity, source, blocks_feedback, status, note, created_at, updated_at, read, help_messages_count}]`. `read`: αυτός ο λογαριασμός το άνοιξε μετά την τελευταία δραστηριότητα (δημιουργία, νέο σήμα, μήνυμα παιδιού)· `help_messages_count`: μόνο πλήθος. `severity`: `high` / `medium`· `source`: `auto` (έλεγχος κινδύνου) / `manual` (CLI)· `blocks_feedback`: κρατά την ανατροφοδότηση όσο είναι ανοιχτό. Σύνολο στο header `X-Total-Count`. `limit` 1–200 (προεπιλογή 50). |
| GET | `/admin/alerts/{id}` | pi, oncall | Το alert, `help_messages:[{at, text}]` (το μήνυμα του ίδιου του παιδιού προς την ομάδα· audit `help_messages_viewed {alert_id, staff_id, count}`) και `events:[{event, from_status, to_status, at, actor_role, count}]`, `event = created \| status_changed \| note_updated \| repeat_signal \| escalated \| help_message`. Το σημειώνει αναγνωσμένο για τον λογαριασμό. **Μόνο ρόλος** (`pi` / `oncall` / `system`), ποτέ label ή staff_id· καμία σημείωση ανά γεγονός (μία σημείωση στο alert). `count`: μόνο στο `repeat_signal`, σήματα συνολικά. |
| POST | `/admin/alerts/{id}/status` | pi, oncall | `{status: in_progress \| closed, note?}` («Ανέλαβα» / «Κλείσιμο»· `new` → `422`). Κλείσιμο επαναφέρει την ανατροφοδότηση. Audit `alert_status_changed {alert_id, from, to, staff_id}`. |
| POST | `/admin/alerts/{id}/escalate` | pi, oncall | Κλιμάκωση alert μεσαίας προτεραιότητας: `blocks_feedback=true`, γεγονός `escalated`, audit `alert_escalated {alert_id, staff_id}`. Κλειστό → `409 alert_closed`. |
| POST | `/admin/alerts/{id}/unread` | pi, oncall | Σήμανση ως μη αναγνωσμένο, μόνο για τον λογαριασμό που το ζητά. → `204`. |
| GET | `/admin/system-status` | pi, oncall | `jobs` (τελευταία εκτέλεση κάθε εργασίας από το `job_runs`), `alert_email` (`{enabled, pending, retrying, failed}`: μόνο πλήθη), `risk` (`{auto_alerts_enabled, lexicon_version, medium_threshold, medium_window_days}`), `photo_components` (`real` / `missing`), `versions` (sha256 των CSV, `rag_sources.csv`, prompt/presenter, μοντέλα), `services` (`db`, `llm`, `photo_pipeline`, `last_card_job`), `foods`, `dataset_versions`. Κανένα δεδομένο συμμετέχοντα. |
| GET | `/admin/participants` | pi | `[{participant_id, arm, active, enrolled_on, study_ended, photo_suspended_until}]`. |
| POST | `/admin/participants/{id}/deactivate` | pi | Απενεργοποίηση χωρίς διαγραφή: `active=false`, ακύρωση όλων των tokens (τα δεδομένα μένουν). Audit με `staff_id`. |
| POST | `/admin/participants/{id}/withdraw` | pi | Ανάκληση συγκατάθεσης = διαγραφή λογαριασμού, **μόνο από εδώ** (Απόφαση 2026-12-22, `docs/withdrawal.md`): χειροκίνητα από την κονσόλα (A06), μετά από αίτημα στην ομάδα. → `200 {participant_id, withdrawn_at}`. Άγνωστος κωδικός `404 not_found`· ήδη ανακλημένος `409 already_withdrawn`. Audit `consent_withdrawn {staff_id}`. |
| GET | `/admin/withdrawals` | pi | Ανακλήσεις: `[{participant_id, withdrawn_at}]`, για να καταστρέψει ο Κύριος Ερευνητής την αντιστοίχιση ονόματος ↔ κωδικού. Audit `withdrawals_viewed {staff_id, rows}`. |

Η εξαγωγή δεδομένων μένει **μόνο CLI** (Κύριος Ερευνητής). Δεν υπάρχει endpoint για A04 (dpia.md:65).

Κανένα admin endpoint δεν επιστρέφει γεύματα ή κείμενα παιδιών.

## Components της φωτογραφίας

| Ρύθμιση | Τιμές | Σημείωση |
|---|---|---|
| `PHOTO_CONTENT_FILTER` | `none` (προεπιλογή) \| `real` | NSFW → face gate → food gate #2 (σειρά στον server). `real`: φορτώνονται μαζί στην εκκίνηση· αν αποτύχει ένα (λείπει αρχείο, λάθος pin), `WARNING` και 503. Κατώφλια και pins: `docs/content-safety.md`. |
| `PHOTO_RECOGNIZER` | `none` (προεπιλογή) \| `olivegemma` | `olivegemma`: `backend/ai_pipeline/vision/olivegemma.py`, τοπικά βάρη, εκτός σύνδεσης. |
| `OLIVEGEMMA_DIR` | `<repo>/models/olivegemma-3b` (Docker: `/models/olivegemma-3b`) | φάκελος με `model.safetensors`, processor/tokenizer, `REVISION.txt` |
| `OLIVEGEMMA_DTYPE` | `bfloat16` \| `float32` | float32 θέλει ~12 GB μόνο για βάρη |
| `OLIVEGEMMA_THREADS` | κενό | `torch.set_num_threads` |
| `OLIVEGEMMA_TIMEOUT_S` | 600 (ΠΡΟΣΧΕΔΙΟ) | μετά: απόρριψη `recognizer_timeout` (μόνο στο audit) |
| `OLIVEGEMMA_TOPK` | 3 | beams = η πρόταση + alternatives |
| `OLIVEGEMMA_INGREDIENTS` | `false` | ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ: γεμίζει τα `components` |
| `OLIVEGEMMA_SHA256` | κενό | του `model.safetensors`· διαφορά = δεν φορτώνεται (503) |
| `OLIVEGEMMA_MAX_QUEUE` | 2 (ΠΡΟΣΧΕΔΙΟ) | αιτήματα σε αναμονή· παραπάνω → `503 photo_busy` |
| `OLIVEGEMMA_PRELOAD` | `false` | `true`: φόρτωση στην εκκίνηση |

There is no demo mode (removed 2026-12-04). The label map (label → `food_id`) is in the database
(`olivegemma_label_map`, `make seed`). `model_id` στο audit: `OliveGemma-3B@<REVISION.txt>`.

## Audit: τι κρατά για την αναγνώριση

| Γεγονός | Κωδικός παιδιού | Περιεχόμενο |
|---|---|---|
| `photo_processed` | **όχι** | `analysis_id`, `stored_bytes: 0`, `model_id`, `model_labels` (έως 10 ετικέτες του μοντέλου, χωρίς σκορ), `resolved_food_ids` (στην ίδια σειρά, `null` όπου δεν βρέθηκε τρόφιμο), `pipeline: "real"`, `shown` (ό,τι είδε το παιδί: `food_id`, μερίδα, `food_id` των alternatives). |
| `text_processed` | **όχι** | `analysis_id`, `model_id` (έκδοση extractor), `n_segments`, `resolved_food_ids` (ανά τμήμα, `null` όπου δεν βρέθηκε), `pipeline: "real"`, `shown`. Χωρίς `model_labels` (θα ήταν λέξεις του παιδιού). |
| `suggestion_outcome` | ναι | Μόνο όταν το `/meals/confirm` έχει `analysis_id` και δημιουργεί νέο γεύμα: `analysis_id`, `meal_id`, `analysis_found`, `items: [{outcome, food_id, instead_of?}]`, `outcome ∈ accepted \| portion_changed \| alternative_chosen \| removed \| added`. |
| `photo_rejected` | ναι | `reason`, `stored_bytes: 0` (χρειάζεται για την αναστολή φωτογραφίας). Για απόρριψη φίλτρου μόνο `reason: "content"`. |
| `screening_rejected` | **όχι** | Απόρριψη από NSFW, face gate ή food gate #2: νέο `analysis_id`, `stage` (`nsfw` / `face` / `food_gate`), `reason`, `scores` (3 δεκαδικά: `p_nsfw`, `face_max`, `s_eff`, `s_sig`, `s_ens`, όσα υπολογίστηκαν), εκδόσεις μοντέλων, `stored_bytes: 0`. Μόνο ημερομηνία (00:00 UTC) και τυχαίο αρνητικό `id`. Του face gate μόνο το μέγιστο score· ποτέ συντεταγμένες ή πλήθος προσώπων. |

Ανατροφοδότηση (Krikri, `docs/decisions/2026-12-01_krikri_presenter_async.txt`): `feedback_generation` (μία γραμμή ανά
προσπάθεια παραγωγής: `message_key`, `outcome` ∈ `llm` / `busy` / `timeout` / `error` / `validator`, μοντέλο, hashes,
κωδικοί validator, χρόνος· κανένα κείμενο) και `feedback_presented` (σε κάθε `GET /feedback/today`: `source`
`template` / `llm`, `reason`, hash του κειμένου που εμφανίστηκε).

Ποτέ bytes εικόνας, διαστάσεις, EXIF ή hash εικόνας, ποτέ το κείμενο του παιδιού ή όνομα που δεν βρέθηκε στον πίνακα.
Μια ανάλυση συνδέεται με παιδί **μόνο** μέσω `suggestion_outcome`, δηλαδή μόνο αν κατέληξε σε επιβεβαιωμένο γεύμα.
Κανένα endpoint (ούτε admin) δεν διαβάζει αυτές τις εγγραφές· πρόσβαση μόνο με εξαγωγή από τη βάση από τον Κύριο
Ερευνητή (`docs/dpia.md`, «Αλλαγές 12–13/11/2026»). Από 2026-12-13 αυτό ελέγχεται στον κώδικα: τα endpoints διαβάζουν
μόνο το allow-list του `app/core/audit.py` (`consent_withdrawn`)· οι εσωτερικοί μετρητές των
services δεν εκθέτουν τίποτα (`docs/database.md`, «Who reads `audit_log`»).

## Δεν υπάρχουν ακόμα

Logout του παιδιού (το token λήγει μόνο του· ανάκληση μόνο από την κονσόλα, `POST /admin/participants/{id}/withdraw`, ή απενεργοποίηση με το admin deactivate· η κονσόλα κάνει έξοδο σβήνοντας το token στον browser), αποτελέσματα, χρόνος ή τράπουλες του παιχνιδιού (Fridge Fight τρέχει στο PWA· το backend δίνει μόνο `/cards` και
`/game/state`). Κατάλογος καρτών (`/cards/catalog`, `card_id`): **καταργήθηκε** (2026-12-23· οι κάρτες έρχονται από
το σύνολο των παγακιών, `docs/game/PLAN.md`). Επίσης εκτός: Αποστολές.
**Επεξεργασία γεύματος δεν θα υπάρξει** (Απόφαση 2026-12-10): διόρθωση = διαγραφή τροφίμου/γεύματος σήμερα και νέα
καταγραφή.
