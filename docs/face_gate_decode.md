# Face gate: είσοδος και αποκωδικοποίηση YuNet (προδιαγραφή)

Μοναδική προδιαγραφή για τις δύο υλοποιήσεις:
`backend/ai_pipeline/vision/yunet.py` (Python) και `frontend/src/ml/yunet.ts` (TypeScript).
Κοινά tests με γνωστή απάντηση: `backend/tests/fixtures/yunet_decode_cases.json`.
Αναφορά: OpenCV 5.1.0, `modules/objdetect/src/face_detect.cpp` (`FaceDetectorYNImpl::postProcess`) και
`modules/dnn/src/nms.inl.hpp` (`NMSFast_`). Η 4.12.0 έχει την ίδια αποκωδικοποίηση.
Αποφάσεις και κατώφλια: `docs/decisions/2026-12-01_face_gate.txt` (ΠΡΟΣΧΕΔΙΟ).

## 1. Μοντέλο

`face_detection_yunet_2026may.onnx` (OpenCV Zoo, GitHub, MIT): τα ίδια βάρη και ο ίδιος γράφος με το 2023mar, με
δυναμικές διαστάσεις. Είσοδος:

| όνομα | σχήμα | τύπος |
|---|---|---|
| `input` | `[1, 3, padH, padW]` | float32 |

Έξοδοι (N_s = (padW/s)·(padH/s), π.χ. για 448×448: 3136, 784, 196):

| όνομα | σχήμα | χρήση |
|---|---|---|
| `cls_8`, `cls_16`, `cls_32` | `[1, N_s, 1]` | ναι |
| `obj_8`, `obj_16`, `obj_32` | `[1, N_s, 1]` | ναι |
| `bbox_8`, `bbox_16`, `bbox_32` | `[1, N_s, 4]` | ναι |
| `kps_8`, `kps_16`, `kps_32` | `[1, N_s, 10]` | **όχι** (σημεία προσώπου· δεν χρειάζονται, δεν διαβάζονται) |

## 2. Είσοδος

Εικόνα RGB uint8 H×W με 1 ≤ H, W ≤ 640 (όριο λογικής εισόδου· η εφαρμογή στέλνει ≤ 448):

1. σειρά καναλιών **BGR** (όπως το `cv2.imread`)·
2. float32 με τιμές 0…255, **χωρίς** κανονικοποίηση ή μέσο όρο (`blobFromImage` με προεπιλογές)·
3. NCHW, η εικόνα πάνω αριστερά, **μηδενικά** δεξιά και κάτω μέχρι padW = ((W−1) div 32 + 1)·32 και
   padH = ((H−1) div 32 + 1)·32, όπως το `padWithDivisor` του OpenCV. Για 448 και 160 δεν προστίθεται τίποτα.

### 2α. Δύο κλίμακες (face_gate.scales / faceGate.scales)

Η εικόνα όπως είναι (≤ 448), και, μόνο αν η μεγαλύτερη πλευρά είναι > small_side (160,
`backend/ai_pipeline/vision/face_gate_params.json`), σμίκρυνση σε (round(W·160/L), round(H·160/L)) με L τη μεγαλύτερη
πλευρά, round της Python (μισό προς το άρτιο), ελάχιστο 1. Σμίκρυνση: Pillow `Image.resize(..., BILINEAR)` στον
server· `pillowBilinear` (ίδια pixels, μεταφορά του `Resample.c` του Pillow 13.0.0) στον browser. Ποτέ μεγέθυνση.
Απόφαση: max(maxScore) στις κλίμακες ≥ threshold.

## 3. Αποκωδικοποίηση

Για κάθε stride s ∈ (8, 16, 32), με cols = padW/s, rows = padH/s, και για r = 0…rows−1, c = 0…cols−1
(πρώτα όλο το stride 8, μετά το 16, μετά το 32· μέσα σε κάθε stride κατά γραμμές):

```
idx   = r·cols + c
score = sqrt( clamp(cls[idx], 0, 1) · clamp(obj[idx], 0, 1) )
αν score < scoreThreshold: παράλειψη
cx = (c + bbox[idx,0]) · s
cy = (r + bbox[idx,1]) · s
w  = exp(bbox[idx,2]) · s
h  = exp(bbox[idx,3]) · s
x  = cx − w/2,  y = cy − h/2          → υποψήφιο (x, y, w, h, score)
```

Το score είναι η **τετραγωνική ρίζα** του γινομένου cls·obj (OpenCV ≥ 4.8), όχι το σκέτο γινόμενο.
Συντεταγμένες στο σύστημα της εισόδου (padW×padH).

## 4. NMS (ίδια συμπεριφορά με `cv::dnn::NMSBoxes`, eta = 1)

Προεπιλογές του `cv2.FaceDetectorYN.create`: nmsThreshold = 0.3, topK = 5000.

1. Αν υπάρχουν 0 ή 1 υποψήφια, επιστρέφονται όπως είναι (το OpenCV δεν καλεί NMS· κρατά και score = threshold).
2. Αλλιώς κάθε κουτί γίνεται ακέραιο ορθογώνιο με **αποκοπή προς το μηδέν** σε x, y, w, h χωριστά (`int(float)`).
3. Μένουν μόνο τα υποψήφια με score **>** scoreThreshold (αυστηρά).
4. Σταθερή ταξινόμηση κατά score φθίνουσα (ισοβαθμίες: σειρά του βήματος 3).
5. Κρατούνται τα πρώτα topK (αν topK > 0).
6. Με τη σειρά: ένα υποψήφιο μένει αν η επικάλυψη με **κάθε** ήδη κρατημένο είναι ≤ nmsThreshold.
7. Επικάλυψη ακέραιων ορθογωνίων a, b: Aa = wa·ha, Ab = wb·hb. Αν Aa + Ab ≤ 0, επικάλυψη = 1.
   Τομή: x1 = max, y1 = max, x2 = min(xa+wa, xb+wb), y2 = min(…)· αν x2 ≤ x1 ή y2 ≤ y1, Aab = 0, αλλιώς
   (x2−x1)(y2−y1). Επικάλυψη = 1 − (1 − Aab/(Aa + Ab − Aab)).
8. Έξοδος: τα κρατημένα, με τη σειρά που κρατήθηκαν (φθίνον score), με τις αρχικές (μη ακέραιες) τιμές.

## 5. Αριθμητική

Το OpenCV κάνει τα βήματα 3–4 σε float32. Η Python τα κάνει σε float32 (numpy). Η TypeScript σε float64
με `Math.fround` στα σημεία σύγκρισης: score, scoreThreshold, nmsThreshold και επικάλυψη στρογγυλεύονται σε
float32 πριν από κάθε σύγκριση. Ανοχή μεταξύ υλοποιήσεων στα tests: 1e-5 (κουτιά και score).

## 6. Μέγιστο score

`maxScore` = μέγιστο score (βήμα 3) σε όλα τα priors όλων των strides· 0 αν δεν υπάρχουν priors.
Όταν maxScore > scoreThreshold, ισούται με το score του πρώτου αποτελέσματος της αποκωδικοποίησης
(το NMS δεν αφαιρεί ποτέ το πρώτο). Εξαίρεση του OpenCV: με score ακριβώς ίσο με το threshold και ≥ 2 υποψήφια,
η αποκωδικοποίηση δεν κρατά κανένα (§4.3). Η απόφαση του face gate χρησιμοποιεί maxScore ≥ threshold, άρα
απορρίπτει και σε αυτή την περίπτωση. Οι συντεταγμένες δεν βγαίνουν ποτέ από τη μνήμη.

## 7. Σφάλματα (fail-closed)

Σφάλμα (όχι «καμία ανίχνευση») όταν: λείπει έξοδος· λάθος πλήθος τιμών· μη πεπερασμένη τιμή σε cls, obj ή bbox·
padW/padH όχι θετικά πολλαπλάσια του 32· w ή h υποψηφίου όχι πεπερασμένο σε float32· εικόνα εκτός 1…640 ή όχι
3 κανάλια. Εδώ αποκλίνουμε σκόπιμα από το OpenCV, που με NaN στο cls δίνει score 1 (μακροεντολές MIN/MAX).
