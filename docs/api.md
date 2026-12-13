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
| POST | `/auth/login` | Κλειδί → JWT. Ίδιο `401` για κάθε αποτυχία· `429` μετά από πολλές αποτυχίες ανά IP, με header `Retry-After` (δευτερόλεπτα)· `403 {"detail": "not_yet_available"}` για την ομάδα ελέγχου πριν το `CONTROL_ACCESS_FROM`· `403 {"study_ended": true}` για την ομάδα παρέμβασης μετά το τέλος της μελέτης. |

Το `403 {"study_ended": true}` έρχεται και σε **κάθε** αίτημα με token, από την επομένη της τελευταίας ημέρας μελέτης
(`enrollment_date + STUDY_DURATION_DAYS − 1`), εκτός αν `POST_STUDY_ACCESS=true`.

## Παιδί (JWT)

| Method | Path | Notes |
|---|---|---|
| GET / PATCH | `/me` | Μόνο `{arm, avatar_id, photo_available, photo_status}`. `photo_status`: `available` / `suspended` / `unavailable` (το PWA δείχνει ίδιο κείμενο για τα δύο τελευταία). Avatar από κλειστή λίστα. |
| POST | `/me/withdraw` | Ανάκληση συγκατάθεσης = διαγραφή λογαριασμού (Απόφαση 2026-12-13, `docs/withdrawal.md`). `{access_key}`: το κλειδί του συμμετέχοντα του token (ίδιο HMAC με το login). → `204`. Λάθος κλειδί: `403 {"detail": "key_mismatch"}` (audit `withdraw_key_mismatch`), μετρά στο ίδιο όριο αποτυχιών ανά IP με το login → `429 too_many_attempts` + `Retry-After`. Μία συναλλαγή: audit `consent_withdrawn` (χωρίς payload), γραμμή στο `withdrawals`, hard delete σε `meal_items`, `meals`, `day_status`, `feedback_records`, `card_drops`, `participants`, `alerts.participant_id` → NULL. Μετά: κάθε token του → `401`, το κλειδί στο login → ίδιο `401` με κάθε άγνωστο κλειδί. |
| GET | `/food-groups` | Οι 11 κύριες ομάδες στη σειρά εμφάνισης: `[{code, label_el, shown, sort}]`. `shown=false`: όχι ως «ομάδα που είχες». `sort`: ακέραια σειρά εμφάνισης από το CSV (δεν είναι τιμή θρεπτικού· η μόνη ακέραια τιμή σε απάντηση προς το παιδί). |
| GET | `/foods/search?q=&group=` | `[{food_id, name_el, food_group}]`, χωρίς θρεπτικά. Με `group` και χωρίς `q`: τα τρόφιμα της ομάδας, αλφαβητικά (έως 50). Άγνωστη ομάδα: `422 unknown_group`. |
| POST | `/meals/photo` | Raw `image/jpeg` (όχι multipart), ≤ 1 MB, πλευρά ≤ 448 px. Προτάσεις, **τίποτα δεν αποθηκεύεται**. Κάθε απόρριψη: `422 {"rejected": true}`. Αναστολή: `403`· χωρίς φίλτρα: `503 {"photo_unavailable": true}`. |
| POST | `/meals/text` | `{text ≤ 300}` → ίδια μορφή προτάσεων. Τίποτα δεν αποθηκεύεται. |
| POST | `/meals/confirm` | `{client_meal_id, eaten_on, meal_slot, source, items:[{food_id, portion, ai_suggested}], analysis_id?}` → `{meal_id, eaten_on, meal_slot, food_groups, created}`. Idempotent (βλ. παρακάτω). `portion`: `small` / `medium` / `large`, η επιλογή του παιδιού στο S08 (προεπιλογή του PWA `medium`). Τα γραμμάρια από τη μερίδα (server). **Η μερίδα δεν αλλάζει ποτέ μετά** (Απόφαση 2026-12-10): δεν υπάρχει `PATCH`/`PUT` σε γεύματα. |
| GET | `/meals?from=&to=` | Μόνο τα γεύματα του ίδιου παιδιού: `{meal_id, eaten_on, meal_slot, source, created_at, items:[{item_id, food_id, name_el, portion, food_group, ai_suggested}]}`. Χωρίς γραμμάρια. Τα διαγραμμένα τρόφιμα και γεύματα δεν εμφανίζονται. |
| DELETE | `/meals/{meal_id}` | Soft delete όλου του γεύματος → `204`. **Μόνο αν `eaten_on` == σήμερα** (today-only deletion, Απόφαση 2026-12-10) (`APP_TIMEZONE`, ρολόι του server), αλλιώς `409 {"detail": "meal_locked"}`· και για backdated γεύμα (καταγράφηκε σήμερα για χθες). Ξένο, ανύπαρκτο ή ήδη διαγραμμένο: `404 not_found`. Audit `meal_deleted`. Αν η ημέρα ήταν πλήρης και μένει με < 2 τρόφιμα, γίνεται μη πλήρης (βλ. `/days/{day}/complete`). Χωρίς ρύθμιση (το `ALLOW_MEAL_DELETE` αφαιρέθηκε). |
| DELETE | `/meals/{meal_id}/items/{item_id}` | Soft delete ενός τροφίμου → `200 {"meal_deleted": bool}` (`true`: ήταν το τελευταίο, διαγράφηκε και το γεύμα). Ίδιοι κανόνες: σήμερα μόνο (`409 meal_locked`), αλλιώς `404`· ήδη διαγραμμένο τρόφιμο `404` (όχι `200`). Audit `meal_item_deleted` (`meal_id`, `food_id`, `eaten_on`, `at`, χωρίς κείμενο). Το διαγραμμένο τρόφιμο φεύγει από `/meals`, `/feedback/today`, rule engine και κάρτες· οι γραμμές μένουν στη βάση (`meal_items.deleted_at`, μετάβαση 006). |
| GET | `/days?from=&to=` | `[{day, completed}]` για κάθε ημέρα του εύρους (έως 31, προεπιλογή σήμερα). |
| POST | `/days/{day}/complete` | Δήλωση «πλήρης ημέρα» (με τουλάχιστον δύο γεύματα, αλλιώς `422 day_has_too_few_meals`). Διαθέσιμη και με `COMPLETE_DAY_MODE=auto`· υπερισχύει. Πλήρης ημέρα που μετά από διαγραφή (τροφίμου ή γεύματος) μένει με λιγότερα από 2 τρόφιμα γίνεται ξανά μη πλήρης (`GET /days` → `completed: false`, audit `day_reopened {day, n_foods, was, reason}`)· μπορεί να δηλωθεί ξανά. Με ≥ 2 τρόφιμα μένει πλήρης, ακόμα κι αν έμεινε ένα γεύμα. |
| GET | `/feedback/today` | `{messages:[{id, text}], food_groups_today}`· rule engine 7 ημερών + presenter + ασφάλεια. Δεν περιμένει ποτέ το LLM: αν δεν υπάρχει έτοιμο κείμενο Krikri, δίνει το σταθερό κείμενο και η παραγωγή γίνεται στο παρασκήνιο (φαίνεται σε επόμενο GET). Με ανοιχτό safety alert: κανένα μήνυμα. `food_groups_today`: μόνο ομάδες με `shown=true`, στη σειρά εμφάνισης. |
| GET | `/cards` | `[{id, tier, day, opened}]`. |
| POST | `/cards/{id}/open` | Ξένη κάρτα `404`. |
| POST | `/ask` | Βοηθός (S13), `{question ≤ 300}` → `{kind, text, sources?, helplines?, suggestions?}`. Με `ASK_ENABLED=false`: `501`. `429 ask_limit` μετά το ημερήσιο όριο· `503 {"ask_busy": true}` / `503 {"ask_unavailable": true}`. |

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

## Admin (`X-Admin-Token`, μόνο από το VPN του ΑΠΘ μέσω Nginx)

| Method | Path | Notes |
|---|---|---|
| GET | `/admin/alerts?status=` | Κωδικός, είδος (`safety` / `operational`), κατηγορία, κατάσταση. `status=new\|in_progress\|closed` για τις καρτέλες. |
| GET | `/admin/alerts/{id}` | Το alert και το χρονολόγιό του: `events:[{event, from_status, to_status, at}]`, `event = created \| status_changed \| note_updated`. Χωρίς το κείμενο της σημείωσης. |
| POST | `/admin/alerts/{id}/status` | `{status, note}`· κλείσιμο ενός safety alert επαναφέρει την ανατροφοδότηση. Γράφει γεγονός στο χρονολόγιο. |
| GET | `/admin/participants` | `[{participant_id, arm, active, enrolled_on, study_ended, photo_suspended_until}]`. |
| POST | `/admin/participants/{id}/deactivate` | Ανάκληση μέσω της ομάδας: `active=false`, ακύρωση όλων των tokens (τα δεδομένα μένουν· η διαγραφή από την εφαρμογή είναι το `POST /me/withdraw`). |
| GET | `/admin/photo-suspensions` | Κωδικός, έως πότε, πλήθος απορρίψεων. Το πλήθος είναι το `n_rejections` του payload του `photo_suspended` (γράφεται τη στιγμή της αναστολής)· ποτέ μέτρηση των `photo_rejected`. |
| GET | `/admin/withdrawals` | Ανακλήσεις από την εφαρμογή: `[{participant_id, withdrawn_at}]` (από τον πίνακα `withdrawals`), για να καταστρέψει ο Κύριος Ερευνητής την αντιστοίχιση ονόματος ↔ κωδικού και τα έντυπα. Τίποτα άλλο για τον συμμετέχοντα. |
| GET | `/admin/system-status` | `photo_components` (`real` / `missing` per component), `versions` (sha256 of the reference CSVs and food tables, `rag_sources.csv`, prompt/presenter versions, models), `services` (`db`, `llm`, `photo_pipeline` `available` / `unavailable`, `last_card_job`), `foods` (`rows`, `loggable`, `excluded`) and `dataset_versions` (one row per loaded food CSV). Κανένα δεδομένο συμμετέχοντα. |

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
μόνο το allow-list του `app/core/audit.py` (`photo_suspended`, `consent_withdrawn`)· οι εσωτερικοί μετρητές των
services δεν εκθέτουν τίποτα (`docs/database.md`, «Who reads `audit_log`»).

## Δεν υπάρχουν ακόμα

Logout (το token λήγει μόνο του· ανάκληση με το admin deactivate ή, από τον ίδιο τον συμμετέχοντα, με το `POST /me/withdraw`), `/game/*` (decks, μάχες: the game will be a
JavaScript framework later; no API is designed). Κατάλογος καρτών (`/cards/catalog`,
περιεχόμενο κάρτας): μόνο πρόταση, `docs/card_catalog_proposal.md`. Επίσης εκτός: Αποστολές, αποτελέσματα παιχνιδιού.
**Επεξεργασία γεύματος δεν θα υπάρξει** (Απόφαση 2026-12-10): διόρθωση = διαγραφή τροφίμου/γεύματος σήμερα και νέα
καταγραφή.
