# PYRAMID: δομή του project και λογική AI

> Κατάσταση στις **29/11/2026**, commit **`5eaf66b`** (`main` = `origin/main`). Γράφτηκε από τον κώδικα και τα αρχεία
> αποφάσεων, όχι από το αρχικό πλάνο. Όλα τα κατώφλια είναι **ΠΡΟΣΧΕΔΙΟ (R7)**. Αν κάτι εδώ διαφέρει από τον κώδικα,
> ισχύει ο κώδικας.

**Σύμβολα:** ✅ υλοποιημένο και συνδεδεμένο στην εφαρμογή · 🟡 υλοποιημένο, με προϋπόθεση ή ανοιχτό θέμα ·
🔵 υλοποιημένο, αλλά **δεν το καλεί η εφαρμογή** · 🧪 demo · ⬜ stub (μόνο `TODO: implement`)

---

## 1. Με μια ματιά

| Κομμάτι | Μοντέλο / μέθοδος | Κατάσταση |
|---|---|---|
| Food gate #1 (browser) | MobileNetV3-Small, ONNX / WASM | ✅ Δεν έχει δοκιμαστεί σε πραγματικό κινητό |
| Φίλτρο NSFW (server) | Falconsai ViT | 🟡 Λειτουργεί. Το κατώφλι 0,5 **δεν έχει μετρηθεί** |
| Food gate #2 (server) | EfficientNet-B0 (ONNX) + SigLIP | 🟡 Λειτουργεί. **Το κριτήριο v2 δεν περνά** (§4.3) |
| Αναγνώριση πιάτου | OliveGemma-3B | 🟡 Λειτουργεί. ~26 λεπτά/εικόνα στη CPU ανάπτυξης, χρειάζεται GPU |
| Κείμενο → τρόφιμα | Ντετερμινιστικοί κανόνες, **χωρίς LLM** | ✅ Η εξαγωγή με Krikri είναι ⬜ |
| Όνομα → `food_id` | Ακριβές όνομα, συνώνυμα, fuzzy | 🧪 Ο κώδικας είναι έτοιμος, αλλά με **24 demo τρόφιμα** |
| Διατροφική αξιολόγηση | Rule engine (EFSA), **χωρίς AI** | 🟡 Λειτουργεί, με demo πίνακα τροφίμων |
| Φιλική διατύπωση | Krikri-8B (προαιρετικό) + validator | 🟡 Χωρίς Krikri δίνει σταθερά κείμενα. Το πραγματικό Krikri δεν έχει μετρηθεί |
| RAG: ευρετήριο και ανάκτηση | multilingual-e5-large + ChromaDB + BM25 | 🔵 Υπάρχει ευρετήριο **draft**, φτιαγμένο πριν από τα φίλτρα |
| RAG: απάντηση (`POST /ask`) | Krikri πάνω σε αποσπάσματα | ⬜ Επιστρέφει **501** |

**Βασική αρχή:** τα μοντέλα **δεν παίρνουν διατροφικές αποφάσεις**. Το AI φιλτράρει εικόνες, προτείνει τρόφιμα και
αλλάζει τη διατύπωση έτοιμων μηνυμάτων. Τις αποφάσεις τις παίρνει ο ντετερμινιστικός rule engine, και κάθε γεύμα το
επιβεβαιώνει το παιδί.

---

## 2. Δομή του repo

```text
pyramid/
├── backend/
│   ├── app/                      FastAPI: API, βάση, ρυθμίσεις, services
│   │   ├── __init__.py           ORT_DISABLE_TELEMETRY=1 πριν από κάθε άλλο import
│   │   ├── main.py               δημιουργία εφαρμογής, φόρτωση φίλτρων στην εκκίνηση
│   │   ├── config.py             ρυθμίσεις και pins μοντέλων
│   │   ├── api/                  endpoints (meals, feedback, foods, cards, admin, ask…)
│   │   ├── services/             photo_pipeline, suggestion, feedback, food_catalog, analysis_audit…
│   │   ├── core/audit.py         μοναδικό σημείο εγγραφής στο audit (append-only)
│   │   ├── db/                   μοντέλα SQLAlchemy (ORM, ΟΧΙ μοντέλα AI)
│   │   └── jobs/                 νυχτερινές κάρτες ✅ · scheduler, safety_monitoring ⬜
│   ├── ai_pipeline/              όλη η λογική AI (§3–§6)· δεν εξαρτάται από το app/
│   │   ├── vision/               φωτογραφία
│   │   ├── text/                 client του Krikri
│   │   ├── presentation/         μηνύματα προς το παιδί και έλεγχος ασφαλείας
│   │   ├── rag/                  βάση γνώσης
│   │   └── food_resolver.py      όνομα → food_id
│   ├── rule_engine/              κανόνες EFSA και ασφάλειας, χωρίς AI
│   ├── alembic/                  4 migrations
│   ├── rag_db/                   [τοπικά] ευρετήριο ChromaDB
│   ├── models/                   παλιές, κενές θέσεις (.gitkeep)· τα βάρη είναι στο /models
│   └── tests/                    unit, api, integration· τα e2e/ είναι stub
├── frontend/                     Vue 3 PWA
│   ├── src/ml/                   foodGate.ts, foodGatePin.ts, imagePrep.ts
│   ├── src/sw/sw.js              service worker, με χωριστή cache για το food gate
│   ├── tests/                    vitest (μαζί με το golden)
│   └── public/models/food_gate/  [τοπικά] αντίγραφο από το sync_models.sh
├── models/                       [τοπικά] βάρη μοντέλων, 6,8 GB
├── data/                         πίνακες EFSA, λεξικά, demo τρόφιμα· efsa_pdfs/ [τοπικά]
├── docs/                         τεκμηρίωση, decisions/, results/, design/
├── scripts/                      εργαλεία, benchmarks, RAG (μερικά ⬜, §9)
├── notebooks/                    8 placeholders (~0,5 KB το καθένα)
├── game/                         Unity: μόνο η δομή φακέλων
├── pilot_study/ paper/ thesis/   υλικό μελέτης και συγγραφής
└── nginx/ docker-compose*.yml    deployment (εκκρεμεί η αλλαγή για τα μοντέλα, §10)
```

---

## 3. Φωτογραφία: η πλήρης ροή

```text
BROWSER
  Πάτημα «Φωτογραφία» → λήψη metadata, μοντέλου και WASM → έλεγχος pin και sha256
  Καρέ (createImageBitmap) → κεντρικό τετράγωνο ≤ 448 px, smoothing 'high'
     ├─ Food gate #1:  P(food) < 0,20 → M05, η εικόνα ΔΕΝ στέλνεται
     └─ Αλλιώς → JPEG 0,85 από το ΙΔΙΟ canvas → POST /api/v1/meals/photo (raw image/jpeg)

SERVER (η εικόνα μένει μόνο στη RAM)
  JWT και δικαίωμα πρόσβασης → διαθέσιμο pipeline (αλλιώς 503) → αναστολή (403)
  prepare():  ≤ 1.048.576 bytes, υπογραφή JPEG, πλευρά ≤ 448 → νέο JPEG (q90, 4:2:0)
              χωρίς EXIF, ICC, XMP ή σχόλια
  NSFW:       P(nsfw) ≥ 0,5 → 422
  Food gate #2:  (P_eff + s_sig) / 2 < 0,5398 → 422
  OliveGemma → ετικέτες → label map → food_id → προτάσεις «σίγουρο» / «ίσως»

ΠΑΙΔΙ
  Διορθώνει και επιβεβαιώνει → POST /meals/confirm → μόνο τότε αποθηκεύεται το γεύμα
```

Ο browser **μόνο απορρίπτει**. Κάθε εικόνα που φτάνει στον server περνά ξανά από όλα τα φίλτρα του, ακόμη κι αν
κάποιος παρακάμψει τον browser.

### Τι γίνεται σε κάθε αποτυχία (fail-closed)

| Περίπτωση | Αποτέλεσμα |
|---|---|
| Λείπει ή δεν ταιριάζει μοντέλο ή metadata στον server | Η εφαρμογή ξεκινά, αλλά η φωτογραφία δίνει **503** |
| Αλλαγή pin από env εκτός development | **Η εφαρμογή δεν ξεκινά**. Σε development γράφει WARNING |
| Σφάλμα φίλτρου, `NaN` ή σκορ εκτός ορίων στο αίτημα | Ίδιο **422** `{"rejected": true}` |
| NSFW, μη φαγητό, λάθος αρχείο ή timeout αναγνώρισης | Ίδιο **422**, χωρίς αιτία προς το παιδί |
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
  - `screening_rejected`: stage, λόγος, σκορ (3 δεκαδικά) και εκδόσεις. Χωρίς κωδικό παιδιού, με τυχαίο αρνητικό
    `id` και μόνο ημερομηνία UTC.
  - `photo_rejected`: κωδικός παιδιού και μόνο `reason="content"`, για την αναστολή.
- **Δεν είναι πλήρης ανωνυμία.** Μένουν τρόποι σύνδεσης: λίγες απορρίψεις την ίδια ημέρα, φυσική σειρά στη βάση και
  εξαγωγή χωρίς ταξινόμηση. Πρέπει να γραφτούν στο DPIA.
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
| OliveGemma revision (μόνο για αναφορά, **όχι pin**) | `254d03a329ca231f5c6ee5f907f0135341dfcfbf` |

> **Παγωμένα:** μοντέλα, κατώφλια, φράσεις και σειρά φράσεων. Δεν επιτρέπεται κβάντιση (int8/fp16). Κάθε τέτοια
> αλλαγή ακυρώνει τη μέτρηση v2.

### 4.2 Πώς υπολογίζονται τα σκορ

**Food gate #1** · `frontend/src/ml/foodGate.ts`
- Κόβει το κεντρικό 224/256 του τετραγώνου, το κάνει 224×224 (`high`) και εφαρμόζει /255, mean/std και NCHW float32.
- Βλέπει το κεντρικό **87,5% κάθε πλευράς**, δηλαδή ~77% της εικόνας που στέλνεται.
- Τρέχει `onnxruntime-web/wasm` 1.31.1 σε ένα νήμα. Πρώτη λήψη: **20,9 MB** (WASM 14,85 + μοντέλο 6,09), πριν από
  τυχόν συμπίεση.
- Το `.onnx` και το WASM μένουν στην cache `pyramid-food-gate-<sha256>-ort<έκδοση>` και μετά από ενημερώσεις της
  εφαρμογής. Το metadata μένει στην cache της έκδοσης, ώστε να μη συγκρούεται με νέο pin.

**NSFW** · `FalconsaiNsfwFilter` στο `backend/ai_pipeline/vision/content_filter.py`
- Softmax του ViT στην κλάση `nsfw` (`0 = normal`, `1 = nsfw`), float32 σε CPU.

**Food gate #2** · `EnsembleFoodGate`, στο ίδιο αρχείο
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

### 4.3 Τι έχει μετρηθεί

**external_v2** (1292 εικόνες: 667 food και 625 non_food). Άλλες 9 `ambiguous` υπάρχουν στα σκορ, αλλά δεν μετρούν.

| Ρύθμιση | Ψευδώς θετικά | FAR, άνω όριο 95% | FRR |
|---|---|---|---|
| **Server (ensemble)** | 6/625 | **2,08%** | 14,24% |
| Browser 0,20 → server | 5/625 | 1,86% | 17,54% |

- **Το κριτήριο (άνω όριο FAR ≤ 2%) δεν περνά στον server.** Εκκρεμεί απόφαση του επιβλέποντα. Η δεύτερη γραμμή δεν
  αλλάζει αυτό το αποτέλεσμα, και το κριτήριο δεν πρέπει να αλλάξει εκ των υστέρων.
- Το v2 μετρήθηκε σε εικόνες ≤ 800 px, **όχι** μετά την επεξεργασία της εφαρμογής. Εκκρεμεί το
  `eval_v2_app_conditions`, μαζί με τα ψευδώς θετικά του NSFW.

| Άλλος έλεγχος | Αποτέλεσμα |
|---|---|
| Golden server (10 εικόνες) | Ίδιες αποφάσεις, μέγιστο \|Δ\| 2,98e-07 (όριο 1e-3) |
| Golden browser (Skia, **όχι πραγματικός browser**) | 0/10 αλλαγές, μέγιστο \|Δ\| 0,0131 (όριο 0,02) |
| Προσομοίωση επεξεργασίας, 10 golden | 0/10 αλλαγές. **Μόνο ένδειξη**: καμία εικόνα κοντά στο κατώφλι |
| NSFW | Χαμηλά σκορ στις golden. **Δεν έχει δοκιμαστεί σε θετικά παραδείγματα** |
| Χρόνος φίλτρων, CPU ανάπτυξης | Διάμεσος ~1,29 s/εικόνα, χωρίς decode και OliveGemma |
| End-to-end: πραγματικά φίλτρα, demo αναγνώριση | 5×200 και 5×422 με ίδιο σώμα, και χωρίς δίκτυο |
| RSS backend, φίλτρα **χωρίς OliveGemma** | 1288 MB στην εκκίνηση, 2017 MB μετά από 10 εικόνες |
| OliveGemma, δοκιμή σε Colab (78 εικόνες, αυστηρός κανόνας) | top-1 74,4%, top-3 80,8%. **Οι δικές μας ήταν μόνο 6** |
| OliveGemma, CPU ανάπτυξης (6 εικόνες) | Ίδιο top-1 με το Colab σε 6/6, ~1544 s/εικόνα, RSS 7,45 GB |

Τα golden ελέγχουν ότι **η υλοποίηση ταιριάζει με το Kaggle**, όχι ότι το μοντέλο είναι καλό. Στο end-to-end, ο έλεγχος
άδειου `TMPDIR` παραμένει **αποτυχημένος**, επειδή το PyTorch δημιουργεί έναν κενό φάκελο `torchinductor_*`. Δεν
βρέθηκε αρχείο εικόνας. Τα αποτελέσματα του end-to-end και της μνήμης καταγράφονται εδώ· στο αρχείο αποφάσεων έχει
γραφτεί μόνο η απόκλιση του `TMPDIR`.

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
Απόφαση κανόνα → (ασφάλεια ενεργή; → κανένα μήνυμα)
  → σταθερό κείμενο → validator → (αποτυχία → κανένα μήνυμα, το Krikri δεν καλείται)
  → Krikri, αν έχει ρυθμιστεί → validator → κείμενο Krikri
                                └─ αποτυχία, σφάλμα ή timeout → σταθερό κείμενο
```
- **Το Krikri μόνο αλλάζει τη διατύπωση.** Δεν βλέπει αριθμούς, και η ηλικία δίνεται ως εύρος.
- **Ο validator** απορρίπτει μεταξύ άλλων αριθμούς, μονάδες, συνδέσμους, όρους δίαιτας ή βάρους και μη ελληνικό
  κείμενο.
- **Ρύθμιση:** χρειάζονται `LLM_BASE_URL` **και** `LLM_MODEL` (OpenAI-compatible: llama.cpp, Ollama ή vLLM). Ο server
  του LLM πρέπει να είναι τοπικός ή στο δίκτυο του ΑΠΘ, αλλά ο κώδικας **δεν το επιβάλλει**.
- **Κατάσταση:** στον έλεγχο του υπολογιστή ανάπτυξης δεν βρέθηκε Krikri, Ollama ή llama.cpp. Το αρχείο αποφάσεων
  αναφέρει ότι η πραγματική συμπεριφορά του Krikri **δεν έχει μετρηθεί**. Εργαλείο: `scripts/eval_krikri_presenter.py`.

---

## 6. RAG: έτοιμη ανάκτηση, χωρίς σύνδεση με την εφαρμογή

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
  κατώφλι «δεν ξέρω» και έλεγχος ασφαλείας της απάντησης.

---

## 7. Βασικές ρυθμίσεις AI

Όλες ορίζονται στο `backend/app/config.py`. Το `.env.example` έχει τις περισσότερες.

| Ρύθμιση | Προεπιλογή | Σημασία |
|---|---|---|
| `ENVIRONMENT` | καμία, **υποχρεωτική** | `development`, `test` ή `production` |
| `PHOTO_CONTENT_FILTER` | `none` | `none` (503), `demo` ή `real` |
| `PHOTO_RECOGNIZER` | `none` | `none` (503), `demo` ή `olivegemma` |
| `DEMO_MODE` | `false` | Βάζει demo όπου υπάρχει `none`. **Μόνο σε development**, όπως κάθε demo |
| `NSFW_THRESHOLD` | `0.5` | Μη μετρημένο |
| `FOOD_GATE_METADATA`, `FOOD_GATE_ONNX_DIR`, `SIGLIP_DIR`, `NSFW_DIR` | `<repo>/models/…` | Διαδρομές μοντέλων |
| `FOOD_GATE_METADATA_SHA256`, `SIGLIP_*`, `NSFW_REVISION`, `NSFW_SHA256` | pins του κώδικα | Αλλάζουν από env μόνο σε development |
| `OLIVEGEMMA_TIMEOUT_S` | `600` | Για τη CPU ανάπτυξης χρειάζεται ~2400. **Το frontend σταματά στα 25 s** |
| `LLM_BASE_URL`, `LLM_MODEL` | κενά | Κενά = μόνο σταθερά κείμενα |

**Τα κατώφλια των food gates δεν είναι ρυθμίσεις.** Διαβάζονται μόνο από το metadata.

---

## 8. Τι πάει στο GitHub και τι μένει τοπικά

### 8.1 Στο GitHub ✅

| Τι | Σημείωση |
|---|---|
| Κώδικας, migrations, tests, scripts | Backend και frontend |
| Pins μοντέλων | Κάθε αλλαγή τους φαίνεται σε diff |
| `docs/`, μαζί με τα `decisions/` | Τεκμηρίωση και αποφάσεις |
| `docs/results/` | Metadata, κατώφλια, αποτελέσματα και σκορ v2, χρόνοι. **Καμία εικόνα** |
| `data/*.csv` | EFSA, λεξικά, label map, demo τρόφιμα, λίστα πηγών RAG |
| `.env.example`, lockfiles, Docker, Nginx | **Ποτέ** πραγματικό `.env` |
| `.gitkeep` | Κρατούν τη δομή των φακέλων |

### 8.2 Μόνο τοπικά, git-ignored 🔒

| Τι | Μέγεθος | Κανόνας στο `.gitignore` | Πώς επανέρχεται |
|---|---|---|---|
| **`models/food_gate_{server,browser}/`** | ~22 MB | `models/`, `*.onnx` | ⚠️ **Μόνο από backup ή το αρχικό Kaggle output** |
| `models/siglip-…/`, `models/nsfw_…/` | ~1,1 GB | `models/`, `*.safetensors` | Hugging Face, με τα pins της §4.1 |
| `models/olivegemma-3b/` | 5,7 GB | `models/`, `*.safetensors` | Hugging Face, με το revision της §4.1 (άδεια Gemma) |
| `frontend/public/models/food_gate/*` | 5,9 MB | `frontend/public/models/` | `scripts/sync_models.sh` |
| `backend/rag_db/*` | ~32 MB | `backend/rag_db/**` | `scripts/ingest_rag_sources.py` (θέλει PDF και e5) |
| `data/efsa_pdfs/*.pdf` | ~40 MB | `data/efsa_pdfs/**` | Για τις πηγές RAG: URL και sha256 στο `rag_sources.csv` |
| `ml_data/**` | κενό | `ml_data/**` | – |
| `venv/` | 6,2 GB | `venv/` | Νέο venv και εγκατάσταση από το `pyproject.toml` |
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
| Βάρη e5 στο `~/.cache/huggingface/` | 2,24 GB | Κατεβαίνουν ξανά, αλλά χωρίς pin μπορεί να αλλάξει η έκδοση |
| Datasets και notebooks εκπαίδευσης/αξιολόγησης (Kaggle) | – | **Δεν υπάρχουν στο repo**, οπότε η εκπαίδευση και η μέτρηση v2 δεν αναπαράγονται από το GitHub |

> **Κάνε τώρα backup** στα δύο `.onnx`, στο metadata και στον φάκελο golden. Τα ONNX είναι δικά μας, και το repo δεν
> αναφέρει δημόσιο σύνδεσμο για να τα ξανακατεβάσεις. Κράτησε το backup ιδιωτικό: **τα βάρη των food gates δεν
> διανέμονται** (το Food-5K επιτρέπεται μόνο για έρευνα).

### 8.4 Μετά από καθαρό `git clone`

Χωρίς τα βάρη δουλεύουν το backend, το κείμενο, η αναζήτηση, οι κανόνες και τα demo. Για τα πραγματικά φίλτρα:

1. **ONNX:** αντίγραψε από το backup κάθε `.onnx` **μαζί με το metadata** στο `models/food_gate_server/` και στο
   `models/food_gate_browser/`.
2. **Hugging Face:** κατέβασε SigLIP και Falconsai με τα revisions της §4.1 (χωρίς `*.pt`/`*.bin`). Γράψε το
   αντίστοιχο revision στο `REVISION.txt` κάθε φακέλου και σύγκρινε το sha256. Το `scripts/download_models.py` και το
   `make models` **δεν το κάνουν** (⬜).
3. **Frontend:** `scripts/sync_models.sh`, μετά `cd frontend && npm ci && npm run build`. Χωρίς το sync, το build
   ολοκληρώνεται με προειδοποίηση, αλλά η φωτογραφία δεν θα είναι διαθέσιμη.
4. **Golden:** αντίγραψε τον φάκελο στο `~/datasets/food_gate_golden/`.
5. **Έλεγχος:**
   ```bash
   cd backend && ../venv/bin/python -m pytest -q -m "not model"
   ../venv/bin/python -m pytest -s -m model tests/integration/test_food_gate_golden.py
   cd ../frontend && npm test && npm run build
   ```

Τελευταία αποτελέσματα, πριν από το commit: backend **633 passed, 0 failed**, 11 skipped, 2 deselected · golden server
**1 passed** · frontend **29 passed**. Από τα skipped, τα tests PostgreSQL χρειάζονται `PG_TEST_URL`. Το test του
πραγματικού OliveGemma δεν έτρεξε.

---

## 9. Τι δεν έχει υλοποιηθεί (⬜)

| Περιοχή | Αρχεία |
|---|---|
| AI | `ai_pipeline/{config,pipeline}.py`, `rag/rag_qa.py`, `text/krikri_text_extractor.py`, `vision/olivegemma_client.py` |
| App | `api/{game,webhooks}.py`, `schemas/{ask,game}.py`, `services/{game,notification}_service.py`, `jobs/{scheduler,safety_monitoring}.py` |
| Scripts | `download_models`, `train_food_gate`, `build_olivegemma_label_map`, `load_efsa_data`, `load_usda_foods`, `seed_database`, `export_pilot_data`, `generate_synthetic_users`, `ingest_efsa_pdfs` |
| Tests | `tests/conftest.py`, `tests/e2e/test_user_journey.py` και στο `integration/`: `test_{card_drop_job,meal_logging,rag_qa,recommendation_flow}.py` |
| Δεδομένα | `greek_foods.csv`, `usda_foods.csv` και `food_aliases.csv` έχουν **0 γραμμές** |

- Τα `make models`, `make rag` και `make seed` καλούν stubs, οπότε **δεν κάνουν τη δουλειά που περιγράφουν**.
- Το `olivegemma_client.py` δεν χρησιμοποιείται. Η πραγματική υλοποίηση είναι στο `olivegemma.py`.
- **Και τα 24 τρόφιμα είναι demo.** Με αυτά, η εφαρμογή **δεν ξεκινά σε production**. Η ποιότητα των προτάσεων και
  της διατροφικής αξιολόγησης εξαρτάται από τον πραγματικό πίνακα.

---

## 10. Ανοιχτά θέματα και επόμενα βήματα

Η σειρά είναι **πρόταση**. Δεν είναι εγκεκριμένο πλάνο.

**Άμεσα**
1. Backup για ONNX, metadata και golden (§8.3).
2. Αρχείο αποφάσεων: να γραφτούν τα αποτελέσματα του end-to-end και του RSS και να διορθωθεί η εκκρεμότητα που λέει ότι
   δεν έτρεξαν. Μένει μόνο η μνήμη με το OliveGemma στον server.
3. **Στάδιο 3, τεκμηρίωση:** `api.md`, `dpia.md`, `backend/README.md`, `THIRD_PARTY_LICENSES.md` και
   `content-safety.md`, που αναφέρει ακόμη TF.js, MobileNetV2 και παλιά κατώφλια. Στο DPIA χρειάζονται: σύνδεση των
   εγγραφών audit, περικοπή, τηλεμετρία, κλείσιμο εξερχόμενης κίνησης και `TMPDIR` σε tmpfs.

**Πριν τον πιλότο**
1. **Πραγματικός πίνακας τροφίμων** με συνώνυμα και πλήρες label map.
2. **Docker και Nginx:** με τις προεπιλογές, το container ψάχνει στο `/models/…`, ενώ το compose συνδέει το
   `backend/models` στο `/app/models`. Έτσι το `real` δίνει 503. Χρειάζονται επίσης HTTPS, `sync_models.sh` πριν από
   το build του frontend και 404 για αρχεία που λείπουν από το `/models/`.
3. **OliveGemma σε GPU:** χρόνος, μνήμη, ουρά και timeouts. Προτείνεται χωριστή διεργασία, ώστε το inference να
   διακόπτεται στο timeout, καθώς και pin του sha256.
4. Κλείσιμο της εξερχόμενης κίνησης στο VM. Η τηλεμετρία του `onnxruntime` κλείνει ήδη στον κώδικα (Απόφαση 18).
5. Δοκιμή σε Android/Chrome και iPhone/Safari, και το test του audit σε πραγματική PostgreSQL.
6. **Αποφάσεις ειδικών:** κριτήριο v2 (επιβλέπων) και ειδοποίηση σε επαναλαμβανόμενο θετικό NSFW
   (παιδίατρος/επιβλέπων). Σήμερα το audit σκόπιμα δεν δείχνει ποιο παιδί είχε θετικό NSFW.
7. Πραγματικά δεδομένα του πιλότου εκτός repo, κυρίως για τα `sus_scores.csv` και `safety_events_log.md` (§8.2).
8. Εξαγωγές του audit με ρητή ταξινόμηση και το `screening_rejected` σε χωριστό αρχείο. Άμεση πρόσβαση σε
   PostgreSQL, WAL και backups μόνο για τον διαχειριστή του server.

**Αν χρησιμοποιηθούν Krikri ή RAG:** αξιολόγηση του πραγματικού Krikri, και όσα αναφέρει η §6 πριν ενεργοποιηθεί το
`/ask`.

**Στο τέλος:** `eval_v2_app_conditions` (v2 σε συνθήκες εφαρμογής και ψευδώς θετικά NSFW), χωρίς αλλαγή κατωφλίου.

**Καθαρισμός, χαμηλή προτεραιότητα**
- Το `pnpm-lock.yaml` είναι παλιό. Το Docker χρησιμοποιεί `package-lock.json`.
- Το `frontend/scripts/screenshots.mjs` χρησιμοποιεί ψεύτικη κάμερα, οπότε μπορεί να καταλήγει στο M05.
- Στη ρίζα υπάρχουν στο git αρχεία εργασίας: `eval.txt`, `eval_review_*.csv`, `inspect_filters.txt` και `inspect.tsx`.
  Τα `eval_review_*.csv` έχουν αποσπάσματα από τις πηγές, οπότε πρώτα πρέπει να ελεγχθεί η άδεια χρήσης τους.
- Τα 8 notebooks είναι placeholders. Αν επιτρέπεται, να προστεθούν τα πραγματικά του Kaggle **χωρίς εικόνες, βάρη ή
  tokens**, ώστε να αναπαράγονται τα αποτελέσματα.

---

## 11. Πού να κοιτάξω για…

| Θέλω να αλλάξω ή να καταλάβω… | Αρχείο |
|---|---|
| Σειρά φίλτρων και `prepare()` | `backend/app/services/photo_pipeline.py` |
| Σκορ NSFW και food gate #2 | `backend/ai_pipeline/vision/content_filter.py` |
| Αναγνώριση πιάτου και «σίγουρο» / «ίσως» | `backend/ai_pipeline/vision/olivegemma.py` |
| Απαντήσεις 422, 403 και 503 | `backend/app/api/meals.py` |
| Audit | `backend/app/core/audit.py`, `backend/app/services/analysis_audit.py` |
| Food gate, λήψη καρέ και cache στον browser | `frontend/src/ml/`, `frontend/src/sw/sw.js` |
| Διατροφικοί κανόνες και ασφάλεια | `backend/rule_engine/` |
| Κείμενα, prompts και validator | `backend/ai_pipeline/presentation/`, `data/*_el.csv` |
| RAG | `backend/ai_pipeline/rag/`, `scripts/ingest_rag_sources.py` |
| **Γιατί** πάρθηκε μια απόφαση | `docs/decisions/` |

**Βασικά αρχεία αποφάσεων:** `2026-11-28_food_gate_integration.txt` (φίλτρα), `2026-11-16_olivegemma_integration.txt`
και `olivegemma_initial_test.txt` (αναγνώριση), `2026-11-06_krikri_presenter.txt` και `2026-10-20_safety_validator.txt`
(μηνύματα), `2026-10-28_rag_ingestion.txt` (RAG), `2026-11-10_backend.txt` και `2026-11-12_backend_gaps.txt` (backend).
