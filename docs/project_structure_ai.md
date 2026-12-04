# PYRAMID: δομή του project, λογική AI και κατάσταση

> Κατάσταση στις **04/12/2026**, branch **`yunet-to-binary-classifier`**: face gate στον server (Στάδια Α–Β,
> `85126ae`), Στάδιο Δ (μέτρηση, `FACE_THRESHOLD = 0,75`, Αποφάσεις 16–20, `ac1de3a`) και Στάδιο Γ (face gate στον
> browser, εφαρμόστηκε 04/12/2026). Μένει η δοκιμή σε πραγματικά κινητά. Γράφτηκε από τον κώδικα
> και τα αρχεία αποφάσεων, όχι από το αρχικό πλάνο. Όλα τα κατώφλια είναι **ΠΡΟΣΧΕΔΙΟ (R7)**. Αν κάτι εδώ διαφέρει
> από τον κώδικα, ισχύει ο κώδικας.

**Σύμβολα:** ✅ υλοποιημένο και συνδεδεμένο στην εφαρμογή · 🟡 υλοποιημένο, με προϋπόθεση ή ανοιχτό θέμα ·
🔵 υλοποιημένο, αλλά **δεν το καλεί η εφαρμογή** · 🧪 demo ·
⬜ stub (μόνο `TODO: implement`) ή δεν υπάρχει

---

## 1. Πού βρισκόμαστε

### 1.1 Κατάσταση ανά κομμάτι

Τρεις βαθμοί: **Κώδικας** (υπάρχει και είναι συνδεδεμένος;), **Έλεγχος** (tests και μετρήσεις με πραγματικά
δεδομένα/μοντέλα), **Πιλότος** (μπορεί να χρησιμοποιηθεί με παιδιά, χωρίς άλλη δουλειά ή απόφαση).

| Κομμάτι | Κώδικας | Έλεγχος | Πιλότος | Τι λείπει |
|---|---|---|---|---|
| **Backend πυρήνας** (login με κλειδί, γεύματα, ημέρες, αναστολή, admin, audit append-only) | ✅ | ✅ 916 tests | 🟡 | Test του audit σε πραγματική PostgreSQL· Docker/HTTPS (§10) |
| **Rule engine** (EFSA, 10 κανόνες, ασφάλεια) | ✅ | ✅ unit | 🧪 | Τρέχει με **24 demo τρόφιμα**· πραγματικός πίνακας τροφίμων |
| **Κείμενο → τρόφιμα** (ντετερμινιστικό) και **όνομα → `food_id`** | ✅ | ✅ | 🧪 | Πραγματικός πίνακας και συνώνυμα |
| **Ανατροφοδότηση** (σταθερά κείμενα + validator 0.3) | ✅ | ✅ | 🟡 | Έγκριση όρων validator (παιδίατρος, διαιτολόγος) |
| **Krikri** (αναδιατύπωση στο παρασκήνιο) | ✅ | 🟡 ψεύτικο LLM | ⬜ | Το v3a **δεν έχει τρέξει**· απόφαση για `PRESENTER_TIMEOUT_SECONDS`· κριτική γιατρού |
| **Food gate #1** (browser, MobileNetV3) | ✅ | 🟡 golden σε Skia | 🟡 | Δοκιμή σε πραγματικά κινητά |
| **NSFW** (server, Falconsai) | ✅ | 🟡 μόνο golden | 🟡 | Κατώφλι 0,5 **μη μετρημένο**· ψευδώς θετικά σε συνθήκες εφαρμογής |
| **Face gate** (server, YuNet) | ✅ | ✅ cv2, golden, v1/v2 | 🟡 | Recall σε πραγματικά πρόσωπα **άγνωστο**· DPIA |
| **Face gate** (browser) | ✅ | ✅ golden ίδιο με τον server, vitest, build | 🟡 | Δοκιμή σε πραγματικά κινητά (στο τέλος, μαζί με τις υπόλοιπες δοκιμές)· recall σε πρόσωπα άγνωστο |
| **Food gate #2** (server, EfficientNet + SigLIP) | ✅ | ✅ v2 | 🟡 | **Το κριτήριο v2 δεν περνά** (άνω όριο FAR 2,08%)· απόφαση επιβλέποντα |
| **Αναγνώριση πιάτου** (OliveGemma-3B) | ✅ | 🟡 Colab/Kaggle T4 | 🟡 | Μέτρηση στη GPU του ΑΠΘ· label map προς πραγματικά τρόφιμα |
| **Frontend PWA** (S01–S12: είσοδος, σήμερα, καταγραφή, ιστορικό, προφίλ) | ✅ | ✅ vitest, build | 🟡 | Δοκιμή σε κινητά· εγκρίσεις κειμένων `[*προς έγκριση]` |
| **Κάρτες** (backend: κανόνες, νυχτερινή εργασία, `GET /cards`) | ✅ | ✅ | 🟡 | Κατάλογος καρτών (μόνο πρόταση) |
| **Κάρτες** (frontend, S14) και **παιχνίδι Unity** | ⬜ | – | ⬜ | Καρτέλα placeholder· ο φάκελος `game/` έχει μόνο `.gitkeep` |
| **Βοηθός / RAG** (`POST /ask`, καρτέλα «Βοηθός») | 🔵 ανάκτηση · ⬜ απάντηση | 🟡 | ⬜ | `/ask` δίνει **501**· ευρετήριο draft (§6) |
| **Αυτόματος εντοπισμός κινδύνου** (`safety_monitoring`) | ⬜ | – | ⬜ | Τα alerts δημιουργούνται μόνο με CLI· απόφαση παιδιάτρου |
| **Deployment** (Docker, Nginx, VM ΑΠΘ) | 🟡 | ⬜ | ⬜ | Διαδρομές μοντέλων στο container, HTTPS, `make models`/`make rag` είναι stubs |
| **Τεκμηρίωση ηθικής** (DPIA, GDPR) | 🟡 outline | – | ⬜ | Στάδιο 3 (§10)· συγκέντρωση των ανοιχτών στο `docs/dpia.md` §7 |

### 1.2 Τα μοντέλα με μια ματιά

| Κομμάτι | Μοντέλο / μέθοδος | Κατάσταση |
|---|---|---|
| Food gate #1 (browser) | MobileNetV3-Small, ONNX / WASM | ✅ Δεν έχει δοκιμαστεί σε πραγματικό κινητό |
| Φίλτρο NSFW (server) | Falconsai ViT | 🟡 Λειτουργεί. Το κατώφλι 0,5 **δεν έχει μετρηθεί** |
| Face gate (server) | YuNet 2026may (OpenCV Zoo), ONNX | 🟡 Λειτουργεί, `FACE_THRESHOLD = 0,75` (Στάδιο Δ). Recall σε πρόσωπα άγνωστο |
| Face gate (browser) | Ίδιο μοντέλο, onnxruntime-web | ✅ Πριν το food gate #1, ίδιο κατώφλι και ίδιες κλίμακες με τον server. Δεν έχει δοκιμαστεί σε πραγματικό κινητό |
| Food gate #2 (server) | EfficientNet-B0 (ONNX) + SigLIP | 🟡 Λειτουργεί. **Το κριτήριο v2 δεν περνά** (§4.3) |
| Αναγνώριση πιάτου | OliveGemma-3B | 🟡 ~26 λεπτά/εικόνα στη CPU ανάπτυξης· **2,6 s στη T4 (float16)** |
| Κείμενο → τρόφιμα | Ντετερμινιστικοί κανόνες, **χωρίς LLM** | ✅ Η εξαγωγή με Krikri είναι ⬜ |
| Όνομα → `food_id` | Ακριβές όνομα, συνώνυμα, fuzzy | 🧪 Ο κώδικας είναι έτοιμος, αλλά με **24 demo τρόφιμα** |
| Διατροφική αξιολόγηση | Rule engine (EFSA), **χωρίς AI** | 🟡 Λειτουργεί, με demo πίνακα τροφίμων |
| Φιλική διατύπωση | Krikri-8B (προαιρετικό, στο παρασκήνιο) + validator 0.3 | 🟡 Χωρίς Krikri δίνει σταθερά κείμενα. Το πραγματικό Krikri **δεν έχει μετρηθεί** με τη ροή της εφαρμογής |
| RAG: ευρετήριο και ανάκτηση | multilingual-e5-large + ChromaDB + BM25 | 🔵 Υπάρχει ευρετήριο **draft**, φτιαγμένο πριν από τα φίλτρα |
| RAG: απάντηση (`POST /ask`) | Krikri πάνω σε αποσπάσματα | ⬜ Επιστρέφει **501** |

**Βασική αρχή:** τα μοντέλα **δεν παίρνουν διατροφικές αποφάσεις**. Το AI φιλτράρει εικόνες, προτείνει τρόφιμα και
αλλάζει τη διατύπωση έτοιμων μηνυμάτων. Τις αποφάσεις τις παίρνει ο ντετερμινιστικός rule engine, και κάθε γεύμα το
επιβεβαιώνει το παιδί.

### 1.3 Τι άλλαξε από τις 29/11

| Ημερομηνία | Τι | Αρχείο αποφάσεων |
|---|---|---|
| 01/12 | Krikri στο παρασκήνιο: το `GET /feedback/today` δεν περιμένει ποτέ το LLM· ουρά, προσπάθειες, audit (`PRESENTER_VERSION` 0.2) | `2026-12-01_krikri_presenter_async.txt` |
| 01/12 | Prompt 0.2, validator 0.3 (αρχή λέξης, ίδιες ομάδες τροφών, μονάδες/συχνότητα, emoji, ουδέτερο γένος) | `2026-12-01_validator_prompt_0.2.txt` |
| 01/12 | Eval v3a του Krikri μέσω της ροής της εφαρμογής, notebook Kaggle (**δεν έχει τρέξει**) | `2026-12-01_eval_v3a.txt` |
| 01–04/12 | Face gate (YuNet): Στάδια Α (μοντέλο, αποκωδικοποίηση), Β (server), Δ (μέτρηση, 0,75) | `2026-12-01_face_gate.txt` |
| 03/12 | OliveGemma στη Kaggle T4: float16 2,61 s/φωτογραφία, 5,85 GiB VRAM, ίδιο όνομα πιάτου με float32 σε 42/42 | `2026-12-03_olivegemma_kaggle.md` |
| 04/12 | Face gate στον browser (Στάδιο Γ): YuNet με onnxruntime-web πριν το food gate #1· κοινό `face_gate_params.json` με τον server· μεταφορά του Pillow BILINEAR (MIT-CMU)· νέο όνομα cache στον service worker | `2026-12-01_face_gate.txt` (Αποφάσεις 21–25) |

---

## 2. Δομή του repo

```text
pyramid/
├── backend/
│   ├── app/                      FastAPI: API, βάση, ρυθμίσεις, services
│   │   ├── __init__.py           ORT_DISABLE_TELEMETRY=1 πριν από κάθε άλλο import
│   │   ├── main.py               δημιουργία εφαρμογής, φόρτωση φίλτρων στην εκκίνηση
│   │   ├── config.py             ρυθμίσεις και pins μοντέλων (MODEL_PINS)
│   │   ├── api/                  endpoints (meals, feedback, foods, cards, admin, ask…)· game, webhooks ⬜
│   │   ├── services/             photo_pipeline, suggestion, feedback (+ ουρά Krikri), food_catalog, analysis_audit…
│   │   ├── core/audit.py         μοναδικό σημείο εγγραφής στο audit (append-only)
│   │   ├── db/                   μοντέλα SQLAlchemy (ORM, ΟΧΙ μοντέλα AI)
│   │   └── jobs/                 νυχτερινές κάρτες ✅ · scheduler, safety_monitoring ⬜
│   ├── ai_pipeline/              όλη η λογική AI (§3–§6)· δεν εξαρτάται από το app/
│   │   ├── vision/               content_filter (NSFW, food gate #2), face_gate + yunet (face gate), olivegemma
│   │   ├── text/                 client του Krikri· krikri_text_extractor ⬜
│   │   ├── presentation/         presenter, prompts, safety_validator (μηνύματα προς το παιδί)
│   │   ├── rag/                  ευρετήριο και ανάκτηση· rag_qa ⬜
│   │   └── food_resolver.py      όνομα → food_id
│   ├── rule_engine/              κανόνες EFSA και ασφάλειας, χωρίς AI
│   ├── alembic/                  4 migrations
│   ├── rag_db/                   [τοπικά] ευρετήριο ChromaDB
│   ├── models/                   παλιές, κενές θέσεις (.gitkeep)· τα βάρη είναι στο /models
│   └── tests/                    unit, api, integration, fixtures· e2e/ και 4 integration είναι stubs
├── frontend/                     Vue 3 PWA
│   ├── src/ml/                   foodGate.ts, foodGatePin.ts, imagePrep.ts, faceGate.ts, yunet.ts, LICENSE-Pillow.txt
│   ├── src/sw/sw.js              service worker, με χωριστή cache για τα μοντέλα
│   ├── tests/                    vitest (μαζί με τα golden)
│   └── public/models/            [τοπικά] food_gate/ και face_gate/, αντίγραφα από το sync_models.sh
├── models/                       [τοπικά] βάρη μοντέλων, ~6,8 GB
├── data/                         πίνακες EFSA, λεξικά, demo τρόφιμα· efsa_pdfs/ [τοπικά]
├── docs/                         τεκμηρίωση, decisions/, results/, design/
├── scripts/                      εργαλεία, benchmarks, eval, RAG (μερικά ⬜, §9)
├── notebooks/                    2 notebooks Krikri (Kaggle v2, v3a) + 7 placeholders (~0,5 KB το καθένα)
├── game/                         Unity: μόνο η δομή φακέλων (.gitkeep)
├── pilot_study/ paper/ thesis/   υλικό μελέτης και συγγραφής
└── nginx/ docker-compose*.yml    deployment (εκκρεμεί η αλλαγή για τα μοντέλα, §10)
```

---

## 3. Φωτογραφία: η πλήρης ροή

```text
BROWSER
  Πάτημα «Φωτογραφία» → λήψη metadata, μοντέλου και WASM → έλεγχος pin και sha256
  Καρέ (createImageBitmap) → κεντρικό τετράγωνο ≤ 448 px, smoothing 'high'
     ├─ Face gate:  face_max ≥ 0,75 (δύο κλίμακες) → M05 «Φωτογράφισε μόνο το πιάτο…», η εικόνα ΔΕΝ στέλνεται
     ├─ Food gate #1:  P(food) < 0,20 → M05, η εικόνα ΔΕΝ στέλνεται
     └─ Αλλιώς → JPEG 0,85 από το ΙΔΙΟ canvas → POST /api/v1/meals/photo (raw image/jpeg)

SERVER (η εικόνα μένει μόνο στη RAM)
  JWT και δικαίωμα πρόσβασης → διαθέσιμο pipeline (αλλιώς 503) → αναστολή (403)
  prepare():  ≤ 1.048.576 bytes, υπογραφή JPEG, πλευρά ≤ 448 → νέο JPEG (q90, 4:2:0)
              χωρίς EXIF, ICC, XMP ή σχόλια
  NSFW:       P(nsfw) ≥ 0,5 → 422
  Face gate:  max score YuNet σε δύο κλίμακες (όπως έρχεται + 160 px) ≥ 0,75 → 422
  Food gate #2:  (P_eff + s_sig) / 2 < 0,5398 → 422
  OliveGemma → ετικέτες → label map → food_id → προτάσεις «σίγουρο» / «ίσως»

ΠΑΙΔΙ
  Διορθώνει και επιβεβαιώνει → POST /meals/confirm → μόνο τότε αποθηκεύεται το γεύμα
```

Ο browser **μόνο απορρίπτει**. Κάθε εικόνα που φτάνει στον server περνά ξανά από όλα τα φίλτρα του, ακόμη κι αν
κάποιος παρακάμψει τον browser. Απόρριψη στον browser (πρόσωπο ή μη φαγητό) δεν στέλνει τίποτα και **δεν** μετρά στο
όριο αναστολής· μετρά μόνο ό,τι απορρίπτει ο server.

### Τι γίνεται σε κάθε αποτυχία (fail-closed)

| Περίπτωση | Αποτέλεσμα |
|---|---|
| Λείπει ή δεν ταιριάζει μοντέλο ή metadata στον server (και του YuNet) | Η εφαρμογή ξεκινά, αλλά η φωτογραφία δίνει **503** |
| Αλλαγή pin από env εκτός development | **Η εφαρμογή δεν ξεκινά**. Σε development γράφει WARNING |
| Σφάλμα φίλτρου, `NaN` ή σκορ εκτός ορίων στο αίτημα | Ίδιο **422** `{"rejected": true}` |
| NSFW, πρόσωπο, μη φαγητό, λάθος αρχείο ή timeout αναγνώρισης | Ίδιο **422**, χωρίς αιτία προς το παιδί |
| Το OliveGemma δεν φορτώνει / γεμάτη ουρά | **503** `photo_unavailable` / `photo_busy`. Δεν μετρούν ως απόρριψη |
| 5 απορρίψεις σε 24 ώρες | Αναστολή φωτογραφίας για 24 ώρες (**403**) |
| Browser: πρόβλημα δικτύου (`retry`) | Μη διαθέσιμη. Το επόμενο πάτημα ξαναδοκιμάζει |
| Browser: sha256, pin, session ή μη έγκυρο σκορ (`failed`) | Μη διαθέσιμη μέχρι να ξαναφορτωθεί η εφαρμογή |

Το κείμενο και η αναζήτηση δεν εξαρτώνται από τα μοντέλα εικόνας (R6). Απαιτούν όμως διαθέσιμο backend, εκτός από
την αναζήτηση στα πρόσφατα τρόφιμα όταν δεν υπάρχει σύνδεση.

### Audit και ιδιωτικότητα
- **Επιτυχία (`photo_processed`):** ετικέτες και `food_id`, χωρίς σκορ και χωρίς κωδικό παιδιού. Το `analysis_id`
  συνδέεται με το παιδί **μόνο αν επιβεβαιώσει** το γεύμα (`suggestion_outcome`).
- **Απόρριψη φίλτρου, δύο εγγραφές:**
  - `screening_rejected`: stage (`nsfw`, `face`, `food_gate`), λόγος, σκορ (3 δεκαδικά: `p_nsfw`, `face_max`,
    `s_eff`, `s_sig`, `s_ens`, όσα υπολογίστηκαν) και εκδόσεις. Χωρίς κωδικό παιδιού, με τυχαίο αρνητικό `id` και
    μόνο ημερομηνία UTC. Του face gate **μόνο** το μέγιστο score: καμία συντεταγμένη, κανένα πλήθος προσώπων.
  - `photo_rejected`: κωδικός παιδιού και μόνο `reason="content"`, για την αναστολή.
- **Δεν είναι πλήρης ανωνυμία.** Μένουν τρόποι σύνδεσης: λίγες απορρίψεις την ίδια ημέρα, φυσική σειρά στη βάση και
  εξαγωγή χωρίς ταξινόμηση. Πρέπει να γραφτούν στο DPIA (`docs/dpia.md` §7).
- Κανένα σκορ δεν φτάνει στον client (R1), και καμία εικόνα δεν γράφεται από τον κώδικα της εφαρμογής (R4).

---

## 4. Μοντέλα εικόνας

### 4.1 Ποια είναι και πώς ελέγχονται

| Μοντέλο | Τοπική θέση | Μέγεθος | Έλεγχος |
|---|---|---|---|
| MobileNetV3-Small | `models/food_gate_browser/` | 5,9 MB | sha256 από το metadata |
| EfficientNet-B0 fine-tuned | `models/food_gate_server/` | 16 MB | sha256 από το metadata |
| SigLIP base patch16-224 | `models/siglip-base-patch16-224/` | 779 MB | Pin revision + sha256 |
| Falconsai NSFW | `models/nsfw_image_detection/` | 328 MB | Pin revision + sha256 |
| YuNet 2026may | `models/face_gate/` | 230 KB | Pin revision (commit GitHub) + sha256 |
| OliveGemma-3B | `models/olivegemma-3b/` | 5,7 GB | **Προαιρετικό** `OLIVEGEMMA_SHA256`, κενό από προεπιλογή |

**Αλυσίδα ελέγχου του food gate:** το pin `175708827e…1dd67` στον κώδικα (`config.py` και `foodGatePin.ts`) ελέγχει το
`food_gate_metadata.json`. Το metadata ορίζει κατώφλια, φράσεις SigLIP, προεπεξεργασία **και** τα sha256 των ONNX.
Έτσι, αλλαγή σε οποιοδήποτε από αυτά χωρίς νέο pin **δεν φορτώνεται**. Το αντίγραφο αναφοράς στο git είναι το
`docs/results/food_gate_v2/food_gate_metadata.json`.

| Pin | Τιμή |
|---|---|
| SigLIP revision | `7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed` |
| SigLIP sha256 | `2c63cb7d1f2e95ba501893cbb8faeb4ea9a3af295498d35097126228659c2af8` |
| Falconsai revision | `96cb0d0342c7afb80cab76ecc58b265fa44da256` |
| Falconsai sha256 | `97b2ce64ec146884b37f98ee7944ca4891aa72f6827dc0cb10684a1cbecd5830` |
| YuNet revision (GitHub `opencv/opencv_zoo`) | `26cc381e4d2594bb9f47a26eb8fd96c94a13660d` |
| YuNet sha256 | `ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0` |
| OliveGemma revision (μόνο για αναφορά, **όχι pin**) | `254d03a329ca231f5c6ee5f907f0135341dfcfbf` |

> **Παγωμένα:** μοντέλα, κατώφλια, φράσεις και σειρά φράσεων των food gates. Δεν επιτρέπεται κβάντιση (int8/fp16).
> Κάθε τέτοια αλλαγή ακυρώνει τη μέτρηση v2.

### 4.2 Πώς υπολογίζονται τα σκορ

**Food gate #1** · `frontend/src/ml/foodGate.ts`
- Κόβει το κεντρικό 224/256 του τετραγώνου, το κάνει 224×224 (`high`) και εφαρμόζει /255, mean/std και NCHW float32.
- Βλέπει το κεντρικό **87,5% κάθε πλευράς**, δηλαδή ~77% της εικόνας που στέλνεται.
- Τρέχει `onnxruntime-web/wasm` 1.31.1 σε ένα νήμα. Πρώτη λήψη: **20,9 MB** (WASM 14,85 + μοντέλο 6,09), πριν από
  τυχόν συμπίεση.
- Τα `.onnx` (food gate και face gate) και το WASM μένουν στην cache
  `pyramid-food-gate-<sha256 food>-face<sha256 face>-ort<έκδοση>` και μετά από ενημερώσεις της εφαρμογής· αλλαγή
  οποιουδήποτε σβήνει την cache. Το metadata μένει στην cache της έκδοσης, ώστε να μη συγκρούεται με νέο pin.

**NSFW** · `FalconsaiNsfwFilter` στο `backend/ai_pipeline/vision/content_filter.py`
- Softmax του ViT στην κλάση `nsfw` (`0 = normal`, `1 = nsfw`), float32 σε CPU.

**Face gate** · `YuNetFaceGate` στο `backend/ai_pipeline/vision/face_gate.py`, αποκωδικοποίηση στο `yunet.py`
- Δύο κλίμακες: η εικόνα όπως έρχεται (≤ 448) και σμίκρυνση BILINEAR με μεγαλύτερη πλευρά 160, γιατί ο YuNet πιάνει
  πρόσωπα ~10–300 px. Είσοδος BGR 0–255, συμπλήρωση στο πολλαπλάσιο του 32 (όπως το OpenCV).
- Score ανά prior = √(cls·obj), όπως το OpenCV ≥ 4.8. Πρόσωπο αν το μέγιστο σε **όλα** τα priors και των δύο κλιμάκων
  είναι ≥ 0,75. Μη πεπερασμένη έξοδος = σφάλμα (απόρριψη), ποτέ «χωρίς πρόσωπο».
- Προδιαγραφή, κοινή για Python και TypeScript: `docs/face_gate_decode.md`. Κοινά tests:
  `backend/tests/fixtures/yunet_decode_cases.json`.
- ~13 ms ανά εικόνα σε CPU (μαζί με decode JPEG).
- Μοντέλο, pins, κατώφλι και δεύτερη κλίμακα: ΜΙΑ πηγή για server και browser,
  `backend/ai_pipeline/vision/face_gate_params.json`.

**Face gate στον browser** · `frontend/src/ml/faceGate.ts`
- Στο ίδιο παγωμένο τετράγωνο, **πριν** το food gate #1, με τις ίδιες δύο κλίμακες και την ίδια αποκωδικοποίηση
  (`yunet.ts`). Η δεύτερη κλίμακα γίνεται με μεταφορά του Pillow BILINEAR (`pillowBilinear`, MIT-CMU), όχι με canvas:
  ίδια pixels με τον server.
- Φορτώνει μετά το food gate (που αρχικοποιεί ort και WASM)· sha256 από το `face_gate_params.json`· fail-closed όπως
  το food gate. Πρόσωπο: η εικόνα δεν στέλνεται, οι είσοδοι μηδενίζονται, M05 με `FACE_REJECT_COPY` [*προς έγκριση].
- Golden ροής browser έναντι server: 0/10 αλλαγές απόφασης, μέγιστο |Δface_max| 6e-07, κλίμακα 160 ίδια pixels.

**Food gate #2** · `EnsembleFoodGate`, στο `content_filter.py`
- **P_eff:** EfficientNet σε ONNX (CPU), με τα transforms `EfficientNet_B0_Weights.IMAGENET1K_V1` (256 → 224,
  bicubic, antialias). Στην εκκίνηση ελέγχονται με το metadata. Το softmax είναι **ήδη μέσα** στο μοντέλο.
- **s_sig:** SigLIP με 12 φράσεις (3 θετικές και 9 αρνητικές). Είναι το άθροισμα των 3 θετικών μετά από softmax στις
  12. Τα χαρακτηριστικά των φράσεων υπολογίζονται μία φορά, στην εκκίνηση.
- **s_ens = (P_eff + s_sig) / 2**, και περνά αν `s_ens ≥ 0,5398`. Η απόφαση χρησιμοποιεί την ακριβή τιμή.
- Ο SigLIP χρειάζεται `torchvision`. Αν πάρει τον processor `…Pil`, η φόρτωση αποτυγχάνει, γιατί αλλάζει το resize.

**OliveGemma** · `OliveGemmaRecognizer` στο `backend/ai_pipeline/vision/olivegemma.py`
- Ρωτά το όνομα του πιάτου και κρατά έως 3 απαντήσεις (beam search). Τρέχει ένα inference τη φορά, με όριο ουράς.
- Αντιστοιχίζει τις ετικέτες μέσω του `data/olivegemma_label_map.csv` (59 γραμμές προς τα **demo** τρόφιμα).
- **«Σίγουρο»:** η 1η ετικέτα αντιστοιχίζεται, και η 2η (αν αντιστοιχίζεται) είναι το ίδιο τρόφιμο ή της ίδιας
  ομάδας. Αλλιώς **«ίσως»**. Δεν βασίζεται σε σκορ του μοντέλου.
- Τα πιθανά υλικά είναι κλειστά (`OLIVEGEMMA_INGREDIENTS=false`). Εκκρεμεί απόφαση διαιτολόγου.
- **dtype (03/12):** BF16 στον server αν η GPU το υποστηρίζει (Ampere+)· αλλιώς float16 με έλεγχο NaN/κενών και
  σύγκριση με float32.

### 4.3 Τι έχει μετρηθεί

**Food gate, external_v2** (1292 εικόνες: 667 food και 625 non_food· άλλες 9 `ambiguous` δεν μετρούν).

| Ρύθμιση | Ψευδώς θετικά | FAR, άνω όριο 95% | FRR |
|---|---|---|---|
| **Server (ensemble)** | 6/625 | **2,08%** | 14,24% |
| Browser 0,20 → server | 5/625 | 1,86% | 17,54% |

- **Το κριτήριο (άνω όριο FAR ≤ 2%) δεν περνά στον server.** Εκκρεμεί απόφαση του επιβλέποντα. Η δεύτερη γραμμή δεν
  αλλάζει αυτό το αποτέλεσμα, και το κριτήριο δεν πρέπει να αλλάξει εκ των υστέρων.
- Σε **συνθήκες εφαρμογής** (τετράγωνο → 448 → JPEG 85 → `prepare()`, μέτρηση του Σταδίου Δ του face gate) το FRR
  του food gate στα food του v2 είναι **13,49%** (90/667). Τα non_food και το NSFW σε συνθήκες εφαρμογής **δεν** έχουν
  μετρηθεί.

**Face gate** (Στάδιο Δ, `scripts/eval_face_gate.py` → `docs/results/face_gate_eval.csv`, κανόνας γραμμένος πριν
από τη μέτρηση):

| Μέτρηση | Αποτέλεσμα |
|---|---|
| Επιλογή: food του v1 (940) | t = 0,75: 11/940 = 1,17% απορρίπτονται (άνω όριο 2,08%)· το 0,70 δεν περνά (2,77%) |
| v2 food (αναφορά) | **2,25%** [1,26–3,68%]· grocery_fruit **6,6%** (7/106) |
| v2 non_food (αναφορά) | 2,72% [1,59–4,32%] |
| Συνολικό FRR food v2 (face Ή food gate) | **15,6%** (104/667)· το face gate προσθέτει 2,1% |
| Οπτικός έλεγχος των 26 ψευδώς θετικών | Κανένα πραγματικό ή απεικονιζόμενο πρόσωπο· 3 με μοτίβο σαν πρόσωπο |
| Ισοδυναμία με `cv2.FaceDetectorYN` (Python και onnxruntime-web) | Ίδιος αριθμός ανιχνεύσεων, μέγιστο \|Δscore\| < 1e-6 |
| **Recall σε πραγματικά πρόσωπα** | **ΔΕΝ μετρήθηκε** (δεν υπάρχουν τέτοιες εικόνες· απόφαση επιβλέποντα) |

Περιορισμός: τα v1/v2 φτιάχτηκαν αφαιρώντας εικόνες που σημείωσε το YuNet, οπότε τα ψευδώς θετικά είναι πιθανότατα
αισιόδοξα.

| Άλλος έλεγχος | Αποτέλεσμα |
|---|---|
| Golden server food gate (10 εικόνες) | Ίδιες αποφάσεις, μέγιστο \|Δ\| 2,98e-07 (όριο 1e-3) |
| Golden browser food gate (Skia, **όχι πραγματικός browser**) | 0/10 αλλαγές, μέγιστο \|Δ\| 0,0131 (όριο 0,02) |
| Golden face gate (10 εικόνες, συνθήκες εφαρμογής) | 10/10 χωρίς πρόσωπο, μέγιστο face_max 0,574 |
| NSFW | Χαμηλά σκορ στις golden. **Δεν έχει δοκιμαστεί σε θετικά παραδείγματα** |
| Χρόνος φίλτρων, CPU ανάπτυξης | NSFW + food gate #2 ~1,29 s/εικόνα· face gate ~13 ms |
| End-to-end: πραγματικά φίλτρα, demo αναγνώριση | 5×200 και 5×422 με ίδιο σώμα, και χωρίς δίκτυο (29/11, πριν από το face gate) |
| RSS backend, φίλτρα **χωρίς OliveGemma** | 1288 MB στην εκκίνηση, 2017 MB μετά από 10 εικόνες |
| OliveGemma, δοκιμή σε Colab (78 εικόνες, αυστηρός κανόνας) | top-1 74,4%, top-3 80,8%. **Οι δικές μας ήταν μόνο 6** |
| OliveGemma, CPU ανάπτυξης (6 εικόνες) | Ίδιο top-1 με το Colab σε 6/6, ~1544 s/εικόνα, RSS 7,45 GB |
| OliveGemma, Kaggle T4 (42 εικόνες, 03/12) | float16: 2,61 s (p95 2,95 s), 5,85 GiB VRAM· float32: 6,02 s, 11,68 GiB |

Τα golden ελέγχουν ότι **η υλοποίηση ταιριάζει με την αναφορά** (Kaggle ή OpenCV), όχι ότι το μοντέλο είναι καλό. Στο
end-to-end, ο έλεγχος άδειου `TMPDIR` παραμένει **αποτυχημένος**, επειδή το PyTorch δημιουργεί έναν κενό φάκελο
`torchinductor_*`. Δεν βρέθηκε αρχείο εικόνας.

---

## 5. Κείμενο, τρόφιμα και ανατροφοδότηση

### 5.1 Κείμενο → τρόφιμα (χωρίς LLM)
```text
Κείμενο (έως 300 χαρακτήρες) → DeterministicTextExtractor («και», κόμμα, μετά «με»)
  → FoodResolver: κανονικοποίηση → ακριβές όνομα → συνώνυμο → fuzzy (≥ 0,85) → αλλιώς κανένα
  → προτάσεις → επιβεβαίωση από το παιδί
```
Σε ισοπαλία ο resolver **δεν μαντεύει**. Το κείμενο του παιδιού δεν γράφεται στο audit. Το
`text/krikri_text_extractor.py` είναι ⬜.

### 5.2 Rule engine (`backend/rule_engine/`, ντετερμινιστικός)
```text
Επιβεβαιωμένα γεύματα (παράθυρο 7 ημερών)
  → 1. assessment: τιμές EFSA για ηλικία και φύλο
  → 2. evaluation: συνήθης πρόσληψη, μόνο από πλήρεις ημέρες
  → 3. κανόνες → έως 2 θέματα την ημέρα
  → 4. ασφάλεια: υπερισχύει πάντα
```
- **10 κανόνες:** σίδηρος, ασβέστιο, νάτριο, φυτικές ίνες, πρωτεΐνη, βιταμίνες A, C, D και B12, φυλλικό.
- Αν λείπει μια τιμή, θεωρείται **άγνωστη, όχι μηδέν**. Η πρωτεΐνη βγαίνει «ανεπαρκή δεδομένα», γιατί η εφαρμογή δεν
  κρατά βάρος.
- Ανοιχτό alert `kind=safety` **σταματά κάθε μήνυμα πρόσληψης**. Δεν υπάρχει αυτόματος εντοπισμός κινδύνου: το
  `safety_monitoring.py` είναι ⬜, και το όριο χαμηλής πρόσληψης ανενεργό μέχρι να αποφασίσει ο παιδίατρος.
- Οι κάρτες (`card_rules.py`) δίνονται ξεχωριστά τη νύχτα, έως 3 την ημέρα, και ποτέ για λιγότερο φαγητό.

### 5.3 Μηνύματα προς το παιδί (`ai_pipeline/presentation/`)
```text
GET /feedback/today (ΔΕΝ καλεί ποτέ το LLM)
  Απόφαση κανόνα → (ασφάλεια ενεργή; → κανένα μήνυμα, σε ΚΑΘΕ GET)
  → σημερινό κείμενο Krikri για το ίδιο message_key; → εμφανίζεται
  → αλλιώς σταθερό κείμενο → validator → (αποτυχία → κανένα μήνυμα)
  → μετά το commit: παραγωγή Krikri στο παρασκήνιο (ουρά, 1 ενεργή κλήση)
       → validator → αποθήκευση → φαίνεται στο ΕΠΟΜΕΝΟ GET
       └─ busy / timeout / error → νέα προσπάθεια σε επόμενο GET (έως 3, ανά 300 s)· validator → τελικό για τη μέρα
```
- **Το Krikri μόνο αλλάζει τη διατύπωση.** Δεν βλέπει αριθμούς, και η ηλικία δίνεται ως εύρος.
- **Ο validator (0.3)** απορρίπτει μεταξύ άλλων αριθμούς, μονάδες και συχνότητα, συνδέσμους, όρους δίαιτας, βάρους ή
  «διαιτολογίου», προσφωνήσεις, διπλό γένος, emoji, τροφές εκτός των επιτρεπόμενων ομάδων και μη ελληνικό κείμενο.
  Οι νέοι όροι είναι ΠΡΟΣΧΕΔΙΟ, προς έγκριση παιδιάτρου και διαιτολόγου.
- **`message_key`:** sha256 από prompt, παραμέτρους, μοντέλο, κανόνα, κατάσταση, ομάδες τροφών και εκδόσεις. Αν
  αλλάξει κάτι, παλιό κείμενο Krikri δεν ξαναχρησιμοποιείται.
- **Audit:** `feedback_generation` (ένα ανά προσπάθεια, χωρίς κείμενα, μόνο hashes και κωδικοί) και
  `feedback_presented` (σε κάθε GET: πηγή, λόγος, hash). Το κείμενο Krikri που πέρασε τον validator αποθηκεύεται στο
  `feedback_records`, ακόμη κι αν δεν εμφανίστηκε ποτέ (θέμα για τη DPIA).
- **Ρύθμιση:** χρειάζονται `LLM_BASE_URL` **και** `LLM_MODEL` (OpenAI-compatible: Ollama, llama.cpp ή vLLM). Ο server
  του LLM πρέπει να είναι τοπικός ή στο δίκτυο του ΑΠΘ, αλλά ο κώδικας **δεν το επιβάλλει**. Μοντέλο αναφοράς:
  `pyramid-krikri` (Ollama, `docs/results/krikri_v2/Modelfile`).
- **Κατάσταση:** στο laptop το όριο των 20 s λήγει σχεδόν πάντα (εκκρεμεί απόφαση για το
  `PRESENTER_TIMEOUT_SECONDS`). Η μέτρηση v2 στο Kaggle έγινε με **άλλο** prompt και validator. Το eval v3a, που
  περνά από τη ροή της εφαρμογής (`scripts/eval_krikri_presenter.py`, `notebooks/krikri_kaggle_v3a.ipynb`), **δεν έχει
  τρέξει**. Το frontend δεν ξαναζητά μόνο του τα μηνύματα όταν τελειώσει η παραγωγή.

---

## 6. RAG: έτοιμη ανάκτηση, χωρίς σύνδεση με την εφαρμογή

Καμία αλλαγή από τις 29/11.

```text
data/rag_sources.csv (sha256, έγκριση) → PDF → καθαρό κείμενο → αποσπάσματα (≤ 180 λέξεις)
  → φίλτρα ποιότητας → embeddings e5 → ChromaDB
Ερώτηση → e5 + BM25 → συνδυασμός (RRF) → αποσπάσματα → ⬜ rag_qa.py → ⬜ POST /ask (501)
```

| Θέμα | Κατάσταση |
|---|---|
| Ευρετήριο | 1994 αποσπάσματα, 10 πηγές EFSA, 1024 διαστάσεις, 06/11/2026 (UTC) |
| Έγκριση | **10/10 πηγές `draft`**, άρα `release=false`. Φορτώνεται μόνο με ρητό `allow_draft=True` (development). 1 ακόμη πηγή είναι `excluded` |
| Φίλτρα ποιότητας (09/11) | **Δεν υπάρχουν στο σημερινό ευρετήριο.** Σε προσομοίωση κόβουν 114/1994. **Χρειάζεται νέο build** |
| Αξιολόγηση | Το 85% hit@1 δείχνει αν βρέθηκε το σωστό **έγγραφο**, όχι αν απαντά το απόσπασμα |
| Ανθρώπινη κρίση | Τα `eval_review_*.csv` έχουν 69 γραμμές το καθένα και **0 απαντήσεις** |
| e5 | Υπάρχει στην cache του Hugging Face (2,24 GB), αλλά **χωρίς pin** (`@default`). Ο κώδικας του e5 δεν επιβάλλει λειτουργία εκτός σύνδεσης |

- Το RAG είναι **ξεχωριστό** από τις ημερήσιες συστάσεις. Οι τιμές αναφοράς προέρχονται μόνο από το `efsa_drv.csv`.
- Το σωστό script είναι το **`scripts/ingest_rag_sources.py`**. Το `ingest_efsa_pdfs.py`, που καλεί το `make rag`,
  είναι stub.
- Πριν συνδεθεί στο `/ask` χρειάζονται τουλάχιστον: εγκεκριμένες πηγές, νέο build, pin του e5, ανθρώπινη αξιολόγηση,
  κατώφλι «δεν ξέρω» και έλεγχος ασφαλείας της απάντησης. Στο frontend η καρτέλα «Βοηθός» δείχνει placeholder (με το
  M08 AIDisclosure).

---

## 7. Βασικές ρυθμίσεις AI

Όλες ορίζονται στο `backend/app/config.py`. Το `.env.example` έχει τις περισσότερες.

| Ρύθμιση | Προεπιλογή | Σημασία |
|---|---|---|
| `ENVIRONMENT` | καμία, **υποχρεωτική** | `development`, `test` ή `production` |
| `PHOTO_CONTENT_FILTER` | `none` | `none` (503), `demo` ή `real` (NSFW + face gate + food gate #2, φορτώνονται μαζί) |
| `PHOTO_RECOGNIZER` | `none` | `none` (503), `demo` ή `olivegemma` |
| `DEMO_MODE` | `false` | Βάζει demo όπου υπάρχει `none`. **Μόνο σε development**, όπως κάθε demo |
| `NSFW_THRESHOLD` | `0.5` | Μη μετρημένο |
| `FACE_THRESHOLD` | `0.75` | Από τον κανόνα του Σταδίου Δ· μόνο με κριτήριο ψευδώς θετικών. Προεπιλογή (και pins `FACE_*`) από το `face_gate_params.json`, κοινό με τον browser |
| `FOOD_GATE_METADATA`, `FOOD_GATE_ONNX_DIR`, `SIGLIP_DIR`, `NSFW_DIR`, `FACE_GATE_DIR` | `<repo>/models/…` | Διαδρομές μοντέλων |
| `FOOD_GATE_METADATA_SHA256`, `SIGLIP_*`, `NSFW_*`, `FACE_REVISION`, `FACE_MODEL_SHA256` | pins του κώδικα | Αλλάζουν από env μόνο σε development |
| `OLIVEGEMMA_TIMEOUT_S` | `600` | Για τη CPU ανάπτυξης χρειάζεται ~2400. **Το frontend σταματά στα 25 s** |
| `LLM_BASE_URL`, `LLM_MODEL` | κενά | Κενά = μόνο σταθερά κείμενα |
| `PRESENTER_TIMEOUT_SECONDS` / `_MAX_ATTEMPTS` / `_RETRY_INTERVAL_SECONDS` / `_MAX_PENDING` | 20 / 3 / 300 / 20 | Παραγωγή Krikri στο παρασκήνιο |

**Τα κατώφλια των food gates δεν είναι ρυθμίσεις.** Διαβάζονται μόνο από το metadata.

---

## 8. Τι πάει στο GitHub και τι μένει τοπικά

### 8.1 Στο GitHub ✅

| Τι | Σημείωση |
|---|---|
| Κώδικας, migrations, tests, scripts | Backend και frontend |
| Pins μοντέλων | Κάθε αλλαγή τους φαίνεται σε diff |
| `docs/`, μαζί με τα `decisions/` | Τεκμηρίωση και αποφάσεις |
| `docs/results/` | Metadata, κατώφλια, αποτελέσματα και σκορ v2, μέτρηση face gate, Krikri v2, χρόνοι. **Καμία εικόνα** |
| `data/*.csv` | EFSA, λεξικά, label map, demo τρόφιμα, λίστα πηγών RAG |
| `.env.example`, lockfiles, Docker, Nginx | **Ποτέ** πραγματικό `.env` |
| `.gitkeep` | Κρατούν τη δομή των φακέλων |

### 8.2 Μόνο τοπικά, git-ignored 🔒

| Τι | Μέγεθος | Κανόνας στο `.gitignore` | Πώς επανέρχεται |
|---|---|---|---|
| **`models/food_gate_{server,browser}/`** | ~22 MB | `models/`, `*.onnx` | ⚠️ **Μόνο από backup ή το αρχικό Kaggle output** |
| `models/siglip-…/`, `models/nsfw_…/` | ~1,1 GB | `models/`, `*.safetensors` | Hugging Face, με τα pins της §4.1 |
| `models/face_gate/` | 230 KB | `models/` | GitHub `opencv/opencv_zoo`, commit και sha256 της §4.1 (MIT) |
| `models/olivegemma-3b/` | 5,7 GB | `models/`, `*.safetensors` | Hugging Face, με το revision της §4.1 (άδεια Gemma) |
| `frontend/public/models/{food_gate,face_gate}/*` | 6,1 MB | `frontend/public/models/` | `scripts/sync_models.sh` |
| `backend/rag_db/*` | ~32 MB | `backend/rag_db/**` | `scripts/ingest_rag_sources.py` (θέλει PDF και e5) |
| `data/efsa_pdfs/*.pdf` | ~40 MB | `data/efsa_pdfs/**` | Για τις πηγές RAG: URL και sha256 στο `rag_sources.csv` |
| `ml_data/**` | κενό | `ml_data/**` | – |
| `venv/` | 6,2 GB | `venv/` | Νέο venv και εγκατάσταση από το `pyproject.toml` (με `[dev]`: opencv-python, scipy) |
| `frontend/node_modules/`, `frontend/dist/` | 288 MB, 21 MB | `node_modules/`, `dist/` | `npm ci`, `npm run build` |
| `frontend/screenshots/` | 9,4 MB | `frontend/screenshots/` | `frontend/scripts/screenshots.mjs` (μπορεί να θέλει ενημέρωση, §10) |
| `.env`, `*.env` | δεν υπάρχει `.env` στη ρίζα ή στο `backend/` | `.env`, `*.env` | Από το `.env.example`, με νέα μυστικά |
| Πραγματικά δεδομένα πιλότου | κανένα σήμερα | `pilot_study/results/`: `*.csv`, `*.xlsx`, `raw/`, **με εξαιρέσεις** | **Ποτέ στο git** (δες την προειδοποίηση) |
| Caches, coverage, αρχεία build | μικρό | διάφοροι | Ξαναδημιουργούνται |

Εξαιρούνται επίσης τα `*.gguf`, `*.bin` και `*.pt`. **Προσοχή:** το `.gitignore` δεν αγνοεί γενικά τις εικόνες. Μια νέα
εικόνα σε φάκελο που δεν αγνοείται **μπορεί να μπει στο git**.

> ⚠️ **Δεδομένα πιλότου:** στο `pilot_study/results/`, τα **`sus_scores.csv`** (με στήλη `participant_code`) και
> **`safety_events_log.md`** είναι **ήδη στο git**. Σήμερα είναι κενά πρότυπα (0 εγγραφές). Αν γραφτούν εκεί πραγματικά
> δεδομένα, θα μπουν στο επόμενο commit που περιλαμβάνει αυτά τα αρχεία, ακόμη κι αν προστεθεί κανόνας στο
> `.gitignore`, γιατί αυτός δεν επηρεάζει αρχεία που υπάρχουν ήδη στο git. **Πριν τον πιλότο:** τα πραγματικά αρχεία
> να κρατιούνται εκτός repo και στο git να μείνουν μόνο κενά πρότυπα με άλλο όνομα.

### 8.3 Εκτός φακέλου repo

| Τι | Μέγεθος | Σημείωση |
|---|---|---|
| `~/datasets/food_gate_golden/` | 1,1 MB | 10 εικόνες και `expected.json`. ⚠️ **Χρειάζεται backup.** Χωρίς τον φάκελο τα golden γίνονται skip |
| `~/datasets/external_v1/`, `~/datasets/external_v2/` | 231 + 145 MB | Datasets αξιολόγησης (manifest με άδεια ανά εικόνα· μόνο για έρευνα). Χρειάζονται για το `scripts/eval_face_gate.py` |
| `~/datasets/face_gate_golden/` | 6,5 MB | Παράγεται από το `scripts/make_face_gate_golden.py` (χρειάζεται opencv-python) |
| `~/datasets/face_gate_review/` | 12 KB | Contact sheet του οπτικού ελέγχου (Απόφαση 20)· μόνο τοπικά |
| Βάρη e5 στο `~/.cache/huggingface/` | 2,24 GB | Κατεβαίνουν ξανά, αλλά χωρίς pin μπορεί να αλλάξει η έκδοση |
| Notebooks εκπαίδευσης/αξιολόγησης food gate (Kaggle) | – | **Δεν υπάρχουν στο repo**, οπότε η εκπαίδευση και η μέτρηση v2 δεν αναπαράγονται από το GitHub |

> **Κάνε backup** στα δύο `.onnx`, στο metadata και στον φάκελο `food_gate_golden`. Τα ONNX είναι δικά μας, και το
> repo δεν αναφέρει δημόσιο σύνδεσμο για να τα ξανακατεβάσεις. Κράτησε το backup ιδιωτικό: **τα βάρη των food gates
> δεν διανέμονται** (το Food-5K επιτρέπεται μόνο για έρευνα).

### 8.4 Μετά από καθαρό `git clone`

Χωρίς τα βάρη δουλεύουν το backend, το κείμενο, η αναζήτηση, οι κανόνες και τα demo. Για τα πραγματικά φίλτρα:

1. **ONNX:** αντίγραψε από το backup κάθε `.onnx` **μαζί με το metadata** στο `models/food_gate_server/` και στο
   `models/food_gate_browser/`.
2. **Hugging Face:** κατέβασε SigLIP και Falconsai με τα revisions της §4.1 (χωρίς `*.pt`/`*.bin`). Γράψε το
   αντίστοιχο revision στο `REVISION.txt` κάθε φακέλου και σύγκρινε το sha256. Το `scripts/download_models.py` και το
   `make models` **δεν το κάνουν** (⬜).
3. **YuNet:** `face_detection_yunet_2026may.onnx` από το `opencv/opencv_zoo` στο commit της §4.1, στο
   `models/face_gate/` μαζί με `REVISION.txt` (το commit) και `LICENSE`· σύγκρινε το sha256.
4. **Frontend:** `scripts/sync_models.sh`, μετά `cd frontend && npm ci && npm run build`. Χωρίς το sync, το build
   ολοκληρώνεται με προειδοποίηση, αλλά η φωτογραφία δεν θα είναι διαθέσιμη.
5. **Golden:** αντίγραψε τον φάκελο στο `~/datasets/food_gate_golden/`.
6. **Έλεγχος:**
   ```bash
   cd backend && ../venv/bin/python -m pytest -q -m "not model"
   ../venv/bin/python -m pytest -s -m model tests/integration/test_food_gate_golden.py \
       tests/integration/test_face_gate_golden.py tests/integration/test_yunet_cv2_golden.py
   cd ../frontend && npm test && npm run build
   ```

Τελευταία αποτελέσματα (04/12/2026, μετά το Στάδιο Γ): backend **918 passed, 0 failed**, 11 skipped ·
model tests του face gate **2 passed** · frontend **90 passed** · build OK. Από τα skipped, τα tests PostgreSQL
χρειάζονται `PG_TEST_URL`. Το test του πραγματικού OliveGemma δεν έτρεξε.

---

## 9. Τι δεν έχει υλοποιηθεί (⬜)

Επαληθεύτηκε στις 04/12: 28 αρχεία έχουν μόνο docstring και `TODO: implement`.

| Περιοχή | Αρχεία |
|---|---|
| AI | `ai_pipeline/{config,pipeline}.py`, `rag/rag_qa.py`, `text/krikri_text_extractor.py`, `vision/olivegemma_client.py` |
| App | `api/{game,webhooks}.py`, `schemas/{ask,game}.py`, `services/{game,notification}_service.py`, `jobs/{scheduler,safety_monitoring}.py` |
| Scripts | `download_models`, `train_food_gate`, `build_olivegemma_label_map`, `load_efsa_data`, `load_usda_foods`, `seed_database`, `export_pilot_data`, `generate_synthetic_users`, `ingest_efsa_pdfs` |
| Tests | `tests/conftest.py`, `tests/e2e/test_user_journey.py` και στο `integration/`: `test_{card_drop_job,meal_logging,rag_qa,recommendation_flow}.py` |
| Frontend | Καρτέλες «Βοηθός» (S13) και «Κάρτες» (S14): `PlaceholderView.vue` |
| Παιχνίδι | `game/unity_project/` και `game/webgl_build/`: μόνο `.gitkeep` |
| Δεδομένα | `greek_foods.csv`, `usda_foods.csv` και `food_aliases.csv` έχουν **0 γραμμές** |
| Notebooks | 7 από τα 9 είναι placeholders (~0,5 KB)· πραγματικά μόνο τα δύο του Krikri |

- Τα `make models`, `make rag` και `make seed` καλούν stubs, οπότε **δεν κάνουν τη δουλειά που περιγράφουν**.
- Το `olivegemma_client.py` δεν χρησιμοποιείται. Η πραγματική υλοποίηση είναι στο `olivegemma.py`.
- **Και τα 24 τρόφιμα είναι demo.** Με αυτά, η εφαρμογή **δεν ξεκινά σε production**. Η ποιότητα των προτάσεων και
  της διατροφικής αξιολόγησης εξαρτάται από τον πραγματικό πίνακα.
- Δεν υπάρχει UI κονσόλας ερευνητή: τα `/admin/*` χρησιμοποιούνται μέσω Swagger (εκτός production) ή `curl`.

### Τι είναι demo (🧪)

| Τι | Πού | Πότε επιτρέπεται |
|---|---|---|
| 24 τρόφιμα και 34 συνώνυμα | `data/demo_foods.csv`, `data/demo_food_aliases.csv` (προεπιλογή του `FOODS_CSV`) | Παντού εκτός production (η εφαρμογή αρνείται να ξεκινήσει) |
| Label map του OliveGemma | `data/olivegemma_label_map.csv` (59 γραμμές προς τα demo τρόφιμα) | – |
| Φίλτρα (NSFW που επιτρέπει τα πάντα, face gate που επιτρέπει τα πάντα, φωτεινότητα) και αναγνώριση (σταθερή πρόταση) | `app/services/photo_pipeline.py` | **Μόνο** `ENVIRONMENT=development` |
| Demo παιδιά, γεύματα, alerts | `scripts/seed_demo.py`, `scripts/demo_backend.sh` (`make demo`) | Μόνο με `DEMO_MODE=true` σε development |

---

## 10. Ανοιχτά θέματα και επόμενα βήματα

Η σειρά είναι **πρόταση**. Δεν είναι εγκεκριμένο πλάνο.

**Άμεσα**
1. Backup για ONNX, metadata και golden (§8.3).
2. **Στάδιο 3, τεκμηρίωση ηθικής:** `docs/dpia.md` και `docs/gdpr-compliance.md`. Τα σημεία που πρέπει να γραφτούν
   είναι συγκεντρωμένα στο `docs/dpia.md` §7.

**Αποφάσεις ειδικών που μπλοκάρουν**
1. **Επιβλέπων:** κριτήριο v2 του food gate (FAR 2,08%)· recall του face gate σε πραγματικά πρόσωπα (αν και πώς θα
   μετρηθεί)· έγκριση της χρήσης Kaggle μόνο για benchmark (OliveGemma).
2. **Παιδίατρος:** κόστος του face gate (~2% φαγητά, ~6–7% φρούτα, συνολικό FRR ~15,6%) σε σχέση με το όριο αναστολής
   (5 απορρίψεις)· όροι του validator 0.3· ειδοποίηση σε επαναλαμβανόμενο θετικό NSFW· κανόνες αυτόματου εντοπισμού
   κινδύνου.
3. **Διαιτολόγος:** πραγματικός πίνακας τροφίμων, λέξεις τροφίμων του validator, υλικά του OliveGemma, αυτόματη
   «πλήρης ημέρα».
4. `PRESENTER_TIMEOUT_SECONDS` για το Krikri στον server του ΑΠΘ.

**Πριν τον πιλότο**
1. **Πραγματικός πίνακας τροφίμων** με συνώνυμα και πλήρες label map.
2. **Docker και Nginx:** με τις προεπιλογές, το container ψάχνει στο `/models/…`, ενώ το compose συνδέει το
   `backend/models` στο `/app/models`. Έτσι το `real` δίνει 503. Χρειάζονται επίσης HTTPS, `sync_models.sh` πριν από
   το build του frontend, 404 για αρχεία που λείπουν από το `/models/` και υλοποίηση του `download_models.py`.
3. **OliveGemma σε GPU του ΑΠΘ:** χρόνος, μνήμη, dtype, ουρά και timeouts. Προτείνεται χωριστή διεργασία, ώστε το
   inference να διακόπτεται στο timeout, καθώς και pin του sha256.
4. **Krikri:** εκτέλεση του eval v3a και κριτική κειμένων από γιατρό, πριν ενεργοποιηθεί.
5. Κλείσιμο της εξερχόμενης κίνησης στο VM. Η τηλεμετρία του `onnxruntime` κλείνει ήδη στον κώδικα.
6. Δοκιμή σε Android/Chrome και iPhone/Safari (food gate, face gate), και το test του audit σε πραγματική PostgreSQL.
7. Πραγματικά δεδομένα του πιλότου εκτός repo, κυρίως για τα `sus_scores.csv` και `safety_events_log.md` (§8.2).
8. Εξαγωγές του audit με ρητή ταξινόμηση και το `screening_rejected` σε χωριστό αρχείο. Άμεση πρόσβαση σε
   PostgreSQL, WAL και backups μόνο για τον διαχειριστή του server. Το `export_pilot_data.py` είναι ⬜.
9. Αυτόματος εντοπισμός κινδύνου (`safety_monitoring.py`) ή γραπτή απόφαση ότι τα alerts μένουν χειροκίνητα.

**Μετά (εκτός της τρέχουσας φάσης):** κάρτες στο frontend (S14) και παιχνίδι Unity· Βοηθός / RAG (όσα αναφέρει η §6)·
εξαγωγή κειμένου με Krikri.

**Στο τέλος:** υπόλοιπο του `eval_v2_app_conditions` (non_food και NSFW σε συνθήκες εφαρμογής), χωρίς αλλαγή
κατωφλίου.

**Καθαρισμός, χαμηλή προτεραιότητα**
- Το `pnpm-lock.yaml` είναι παλιό. Το Docker χρησιμοποιεί `package-lock.json`.
- Το `frontend/scripts/screenshots.mjs` χρησιμοποιεί ψεύτικη κάμερα, οπότε μπορεί να καταλήγει στο M05.
- Στη ρίζα υπάρχουν στο git αρχεία εργασίας: `eval.txt`, `eval_review_*.csv`, `inspect_filters.txt` και `inspect.tsx`.
  Τα `eval_review_*.csv` έχουν αποσπάσματα από τις πηγές, οπότε πρώτα πρέπει να ελεγχθεί η άδεια χρήσης τους.
- Τα 7 notebooks-placeholders: αν επιτρέπεται, να προστεθούν τα πραγματικά του Kaggle **χωρίς εικόνες, βάρη ή
  tokens**, ώστε να αναπαράγονται τα αποτελέσματα.
- Οι λίστες λέξεων του validator 0.3 είναι στον κώδικα· προτείνεται μεταφορά σε CSV.
- Δεν υπάρχει ruff ή mypy στο venv, οπότε το `make lint` δεν τρέχει τοπικά.

---

## 11. Πού να κοιτάξω για…

| Θέλω να αλλάξω ή να καταλάβω… | Αρχείο |
|---|---|
| Σειρά φίλτρων και `prepare()` | `backend/app/services/photo_pipeline.py` |
| Σκορ NSFW και food gate #2 | `backend/ai_pipeline/vision/content_filter.py` |
| Face gate (δύο κλίμακες, κατώφλι, pins) | `backend/ai_pipeline/vision/face_gate.py`, `yunet.py`, `docs/face_gate_decode.md` |
| Αναγνώριση πιάτου και «σίγουρο» / «ίσως» | `backend/ai_pipeline/vision/olivegemma.py` |
| Απαντήσεις 422, 403 και 503 | `backend/app/api/meals.py` |
| Audit | `backend/app/core/audit.py`, `backend/app/services/analysis_audit.py` |
| Food gate, face gate, λήψη καρέ και cache στον browser | `frontend/src/ml/`, `frontend/src/sw/sw.js` |
| Διατροφικοί κανόνες και ασφάλεια | `backend/rule_engine/` |
| Κείμενα, prompts, validator και ουρά Krikri | `backend/ai_pipeline/presentation/`, `backend/app/services/feedback_service.py`, `data/*_el.csv` |
| RAG | `backend/ai_pipeline/rag/`, `scripts/ingest_rag_sources.py` |
| **Γιατί** πάρθηκε μια απόφαση | `docs/decisions/` |

**Βασικά αρχεία αποφάσεων:** `2026-11-28_food_gate_integration.txt` (φίλτρα), `2026-12-01_face_gate.txt` (face gate),
`2026-11-16_olivegemma_integration.txt`, `olivegemma_initial_test.txt` και `2026-12-03_olivegemma_kaggle.md` (αναγνώριση),
`2026-11-06_krikri_presenter.txt`, `2026-12-01_krikri_presenter_async.txt`, `2026-12-01_validator_prompt_0.2.txt`,
`2026-12-01_eval_v3a.txt` και `2026-10-20_safety_validator.txt` (μηνύματα), `2026-10-28_rag_ingestion.txt` (RAG),
`2026-11-10_backend.txt` και `2026-11-12_backend_gaps.txt` (backend).
