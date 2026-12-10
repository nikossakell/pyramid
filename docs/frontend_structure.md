# Δομή του frontend του PYRAMID

Περιγραφή του `frontend/` όπως είναι σήμερα (κλάδος `cleanup-real-data`, 2026-12-10). Ο κώδικας είναι η πηγή αλήθειας·
όπου υπάρχει απόκλιση από άλλα docs, βλ. §10.

## 1. Stack και εκδόσεις

Από το `frontend/package.json` (`pyramid-frontend` 0.5.0). Σε παρένθεση η εγκατεστημένη έκδοση στο `node_modules`.

| Κομμάτι | Δήλωση | Εγκατεστημένη | Ρόλος |
|---|---|---|---|
| Vue | `^3.5.0` | 3.5.45 | SFC με `<script setup lang="ts">` |
| Vue Router | `^4.4.0` | 4.6.5 | `createWebHistory`, lazy views |
| Pinia | `^2.2.0` | 2.3.1 | setup stores (`defineStore('x', () => …)`) |
| Vite | `^5.4.0` | 5.4.21 | dev server, build, δύο custom plugins |
| `@vitejs/plugin-vue` | `^5.1.0` | 5.2.4 | |
| TypeScript | `~5.6.0` | 5.6.3 | `strict`, alias `@/* → src/*` |
| vue-tsc | `^2.1.0` | 2.2.12 | typecheck στο build |
| vitest | `3.2.4` | 3.2.4 | unit tests (`frontend/tests/`) |
| onnxruntime-web | `1.31.1` | 1.31.1 | face gate και food gate στον browser (wasm) |
| `@napi-rs/canvas` | `1.2.1` (dev) | | canvas σε Node για τα tests των gates |

**PWA / service worker:** χωρίς plugin (όχι `vite-plugin-pwa`). Το `src/sw/sw.js` γίνεται `dist/sw.js` από το plugin
`serviceWorker()` του `vite.config.ts`, που αντικαθιστά τα `__SW_VERSION__`, `__FOOD_GATE_SHA256__`,
`__FACE_GATE_SHA256__`, `__ORT_VERSION__`. Καταχωρείται στο `main.ts` μόνο όταν `import.meta.env.PROD`. Manifest:
`public/manifest.json`, εικονίδια στο `public/icons/`.

## 2. Δέντρο του `frontend/src`

```
src/
├── main.ts                 createApp + Pinia + router, CSS, καταχώρηση SW (μόνο PROD)
├── App.vue                 κέλυφος: SideNav (expanded), OfflineBanner, RouterView, Toast, HelpSheet, M09, Diagnostics· flush ουράς
├── router/index.ts         διαδρομές, beforeEach (token / onboarding), onError → S20β, installApiHandlers
├── api/                    λεπτά modules ανά resource πάνω από τον client
│   ├── client.ts           fetch wrapper: /api/v1, Bearer, ApiError, 401/403/429, timeout
│   ├── auth.ts             POST /auth/login
│   ├── me.ts               GET/PATCH /me
│   ├── meals.ts            /meals, /days, /meals/photo, /meals/text, /meals/confirm, DELETE· τύποι και MEAL_SLOTS
│   ├── foods.ts            /food-groups, /foods/search
│   ├── feedback.ts         GET /feedback/today
│   ├── cards.ts            GET /cards (μόνο λίστα)
│   ├── ask.ts              POST /ask (Βοηθός), timeout 300 s
│   └── diagnostics.ts      GET /diagnostics και τύποι σταδίων
├── stores/                 Pinia (βλ. §4): auth, me, meals, log, queue, ui, chat, diagnostics
├── views/                  μία οθόνη ανά διαδρομή (βλ. §3)
├── components/
│   ├── album/FoodSticker.vue      «αυτοκόλλητο» τροφίμου (εικονίδιο ομάδας ή αρχικό)
│   ├── history/MealDetail.vue     S12β περιεχόμενο + M07 διαγραφή (σελίδα και πάνελ)
│   ├── log/                       NewLogSheet (S05), SlotChips, SlotPicker
│   ├── modals/                    M01 HelpSheet, M04 CameraPermission, M05 NotFoodDetected, M06 LowConfidence,
│   │                              M08 AIDisclosure, M09 SessionExpired, M10 LeaveStudyInfo
│   ├── today/                     C11 MealSlotList, C12 FoodGroupSummary, C13 WeekDots, C14 FeedbackMessage,
│   │                              C17 CardTeaser, C30 DayCompletePrompt
│   └── ui/                        βασικά δομικά (βλ. §6), avatars.ts (8 avatars → avatar_01…08)
├── composables/useBreakpoint.ts   compact <600 · medium 600–1023 · expanded ≥1024 (matchMedia, κοινό state)
├── lib/
│   ├── copy.ts             κείμενα προς έγκριση (PRIVACY_PHOTO_COPY, PHOTO_UNAVAILABLE_COPY, FACE_REJECT_COPY …)
│   ├── dates.ts            ISO ημερομηνίες τοπικής ζώνης, addDays, weekStart
│   └── uuid.ts             UUID v4 για client_meal_id
├── ml/
│   ├── imagePrep.ts        καρέ/αρχείο → τετράγωνο canvas ≤448 px → JPEG ≤1 MB (χωρίς EXIF)
│   ├── faceGate.ts         YuNet (onnxruntime-web), 2 κλίμακες, port του Pillow bilinear
│   ├── yunet.ts            είσοδος/αποκωδικοποίηση YuNet (καθαρές συναρτήσεις, ίδιες με το yunet.py)
│   ├── foodGate.ts         MobileNetV3-Small, μόνο απορρίπτει· διαβάζει κατώφλι/προεπεξεργασία από metadata
│   ├── foodGatePin.ts      pin sha256 του food_gate_metadata.json
│   └── LICENSE-Pillow.txt  άδεια για τον κώδικα του Pillow
├── styles/tokens.css       design tokens (χρώματα, τυπογραφία, breakpoints, dark theme)
├── styles/base.css         reset, γραμματοσειρές, βασικά στοιχεία
└── sw/sw.js                service worker (πηγή· βγαίνει ως dist/sw.js)
```

Εκτός `src/`: `public/` (landing στο `/`, `models/` για τα δύο .onnx + metadata, fonts, icons, manifest),
`tests/` (vitest), `scripts/screenshots.mjs` (Playwright σε 4 πλάτη), `Dockerfile` (build → nginx), `vite.config.ts`.

## 3. Routing

Όλες οι views φορτώνονται lazy (`() => import(...)`). `meta.public` = χωρίς token, `meta.offlineText` = κείμενο της
OfflineBanner.

| Διαδρομή | Όνομα | View | Οθόνη | public |
|---|---|---|---|---|
| `/` | — | redirect → `/app` | (landing από nginx/Vite) | |
| `/app` | splash | SplashView | S01 | ✓ |
| `/login` | login | LoginView | S02 | ✓ |
| `/onboarding` | onboarding | OnboardingView | S03 | |
| `/today` | today | TodayView | S04 | |
| `/log` | log | TodayView `{openLog: true}` → NewLogSheet | S05 | |
| `/log/camera` | camera | CameraView | S06 | |
| `/log/analysis` | analysis | AnalysisView | S07 (+M05, M06) | |
| `/log/confirm` | confirm | ConfirmView | S08 | |
| `/log/text` | text | TextLogView | S09 | |
| `/log/search` | search | SearchView | S10 | |
| `/log/saved` | saved | SavedView | S11 | |
| `/history` | history | HistoryView | S12 | |
| `/history/meal/:id` | meal | MealDetailView | S12β | |
| `/chat` | chat | ChatView | S13 | |
| `/cards` | cards | PlaceholderView `{tab:'cards'}` | S14 (placeholder) | |
| `/profile` | profile | ProfileView | S17 | |
| `/privacy` | privacy | PrivacyView | S18 | |
| `/study-ended` | study-ended | StudyEndView | S19 | ✓ |
| `/error` | error | ErrorView | S20β | ✓ |
| `/not-yet` | not-yet | NotYetOpenView | S21 | ✓ |
| `/:pathMatch(.*)*` | — | redirect → `/app` | | |

**Guards.**
- `router.beforeEach`: συνδεδεμένος στο `/login` → `today` ή `onboarding`· public → περνά· χωρίς έγκυρο token
  (`auth.isLoggedIn`: token και `expiresAt` στο μέλλον) → `login`· χωρίς `onboarded` → `onboarding`.
- `study_ended` και ομάδα ελέγχου **δεν** ελέγχονται στον router. Τα χειρίζεται ο API client σε οποιαδήποτε απάντηση:
  403 `{"study_ended": true}` → logout + `me.clear()` + `/study-ended`· 403 `not_yet_available` → `/not-yet` (ο server
  το δίνει στην ομάδα ελέγχου πριν το `CONTROL_ACCESS_FROM`). 401 με token → `auth.expire()` → M09.
- `router.onError` (π.χ. αποτυχία φόρτωσης chunk) → `/error`.

```mermaid
flowchart TD
  L["/ (landing)"] --> S01["/app S01 Splash"]
  S01 -->|χωρίς token| S02["/login S02"]
  S01 -->|token| S04
  S02 -->|πρώτη φορά| S03["/onboarding S03"] --> S04["/today S04"]
  S02 -->|onboarded| S04
  S04 --> S05["/log S05 NewLogSheet"]
  S05 -->|Φωτογραφία| S06["/log/camera S06"] --> S07["/log/analysis S07"]
  S05 -->|Γράψε| S09["/log/text S09"]
  S05 -->|Ψάξε| S10["/log/search S10"]
  S07 -->|προτάσεις| S08["/log/confirm S08"]
  S07 -->|recognized=false| S09
  S07 -->|M06 «Τίποτα»| S10
  S09 --> S08
  S10 --> S08
  S08 -->|Σωστό, αποθήκευσε| S11["/log/saved S11"] --> S04
  S04 --> S12["/history S12"] --> S12b["/history/meal/:id S12β"]
  S04 --> S13["/chat S13"]
  S04 --> S14["/cards S14 placeholder"]
  S04 --> S17["/profile S17"] --> S18["/privacy S18"]
  API{{"API client"}} -.->|403 study_ended| S19["/study-ended S19"]
  API -.->|403 not_yet_available| S21["/not-yet S21"]
  API -.->|401| M09["M09 → /login"]
```

Στο expanded (≥1024) το `App.vue` δείχνει `SideNav` σε κάθε μη-public οθόνη εκτός της κάμερας· σε compact/medium κάθε
view βάζει μόνο του `TopBar` και `BottomNav`.

## 4. State (Pinia)

| Store | Τι κρατά | Πού μένει |
|---|---|---|
| `auth` | `token`, `expiresAt`, `onboarded`, `sessionExpired` (M09)· `login/logout/expire/markOnboarded` | localStorage: `pyramid.token`, `pyramid.token_expires_at`, `pyramid.onboarded`. Το κλειδί πρόσβασης ποτέ |
| `me` | `/me` (`arm`, `avatar_id`, `photo_status`)· `favouriteFood` | `me` στη μνήμη· `pyramid.favourite_food` σε localStorage (δεν στέλνεται στον server) |
| `meals` | γεύματα εβδομάδας (+ εύρη του S12), ημέρες, ομάδες, feedback, κάρτες | μνήμη + cache `pyramid.cache.v1` σε localStorage για offline S04δ· σβήνει στο logout |
| `log` | πρόχειρη καταγραφή: slot, ημέρα, source, `analysis_id`, `client_meal_id`, items, κείμενο, `image` (Blob) | **μόνο μνήμη**· η εικόνα μηδενίζεται μετά το S07 |
| `queue` | ουρά offline επιβεβαιώσεων | localStorage `pyramid.queue.v1` |
| `ui` | θέμα, `online`, toasts, `helpOpen`, `reduceMotion` | `pyramid.prefs` (μόνο `theme`) σε localStorage |
| `chat` | μηνύματα Βοηθού, suggestions, `pending`, `timedOut`, `disabled` | μόνο μνήμη (χάνεται στην ανανέωση) |
| `diagnostics` | `/diagnostics`, ίχνος τελευταίας φωτογραφίας / ερώτησης / feedback | μόνο μνήμη |

**IndexedDB δεν χρησιμοποιείται πουθενά.** Η Cache Storage χρησιμοποιείται μόνο από τον service worker (app shell και
μοντέλα, ποτέ `/api/`).

**Ουρά offline (`stores/queue.ts`).** Μόνο καταγραφές από αναζήτηση (`source = 'manual'`)· κείμενο και φωτογραφία θέλουν
server. Το `ConfirmView` καλεί `queue.enqueue({body, names, groups})` όταν η αποστολή αποτύχει offline. Το `App.vue`
καλεί `queue.flush()` στο mount και σε κάθε `online`. Το flush στέλνει με τη σειρά `POST /meals/confirm` με το ίδιο
`client_meal_id` (idempotent): 422/409 → αφαιρείται + toast «Αυτή η καταγραφή δεν στάλθηκε…»· οποιοδήποτε άλλο σφάλμα
σταματά το flush και κρατά την εγγραφή. Το `MealSlotList` δείχνει τις εκκρεμείς ως «σε αναμονή αποστολής».

## 5. API layer

`api/client.ts`:
- `fetch` προς `API_BASE = '/api/v1'` στο ίδιο origin· στο dev ο Vite κάνει proxy το `/api` στο `http://localhost:8000`,
  στην παραγωγή ο nginx (`nginx/sites-available/pyramid.conf`).
- `Authorization: Bearer <JWT>` από `handlers.token()` (= `useAuthStore().token`), εκτός αν `auth: false` (login).
  `credentials: 'omit'` (χωρίς cookies).
- Σώμα JSON ή raw `image/jpeg` (`blob`). Προαιρετικό `timeoutMs` μέσω `AbortController`.
- Σφάλματα → `ApiError(status, detail, body, retryAfter)`. `status 0` (`OFFLINE`) για δίκτυο/abort (`detail`
  `offline` ή `aborted`). Το `detail` κανονικοποιείται: `study_ended`, `rejected`, `photo_unavailable`, string `detail`,
  `validation_error`.
- 401 με token → `onUnauthorized` · 403 `study_ended` → `onStudyEnded` · 403 `not_yet_available` → `onNotYetAvailable`
  · 429 → `retryAfter` (LoginView: κλείδωμα). Τα 503 δεν έχουν κεντρικό χειρισμό: `AnalysisView` (503
  `photo_unavailable` → ουδέτερο κείμενο), `chat` store (503 `ask_busy` ή μη διαθέσιμος), αλλιώς γενικό μήνυμα της view.
- Οι handlers εγκαθίστανται στο `router/index.ts` (`installApiHandlers`).

| Endpoint | Συνάρτηση | Καλείται από |
|---|---|---|
| `POST /auth/login` | `auth.login` | `stores/auth` ← `LoginView` |
| `GET /me` | `getMe` | `stores/me.load` ← Splash, Login, Onboarding, Today, NewLogSheet, Analysis, Profile |
| `PATCH /me` | `updateMe` | `stores/me.setAvatar` ← Onboarding, Profile |
| `GET /meals` | `listMeals` | `stores/meals.loadToday/loadRange` ← Today, Search, Confirm, History, MealDetailView |
| `GET /days` | `listDays` | `stores/meals` (ίδιοι) |
| `POST /days/{day}/complete` | `completeDay` | `stores/meals.completeToday` ← TodayView (C30) |
| `POST /meals/photo` | `analyzePhoto` | `AnalysisView` |
| `POST /meals/text` | `analyzeText` | `TextLogView` |
| `POST /meals/confirm` | `confirmMeal` | `ConfirmView`, `stores/queue.flush` |
| `DELETE /meals/{id}` | `deleteMeal` | `components/history/MealDetail` (M07) |
| `GET /food-groups` | `getFoodGroups` | `stores/meals` |
| `GET /foods/search` | `searchFoods` | `SearchView` |
| `GET /feedback/today` | `getFeedbackToday` | `stores/meals.loadToday` |
| `GET /cards` | `listCards` | `stores/meals.loadToday` (CardTeaser, badge) |
| `POST /ask` | `askQuestion` | `stores/chat.ask` ← `ChatView` |
| `GET /diagnostics` | `getDiagnostics` | `stores/diagnostics.load` ← `App.vue` (μετά το login), DiagnosticsPanel |

## 6. Components και styles

**Views** (`src/views/`) = μία ανά διαδρομή, φορτώνουν δεδομένα μέσω stores και πλοηγούν. **Components** = χωρίς
δική τους διαδρομή. Τα κυριότερα επαναχρησιμοποιούμενα:

| Component | Props | Emits | Χρήση |
|---|---|---|---|
| `ui/AppButton` | `variant` (primary/secondary/ghost/destructive), `loading`, `disabled` | (native click) | παντού |
| `ui/TopBar` | `title`, `back`, `avatar`, `tone` (cover/dark/light), `backTo`· slots `row`, default | | 23 views/components |
| `ui/BottomNav` | `active`, `badge` | | Today, History, Chat, Profile, Placeholder |
| `ui/SideNav` | `active: NavKey` | | `App.vue` (expanded) |
| `ui/BottomSheet` | `open`, `title`, `dismissible`, `tone` (default/help), `closeButton`, `labelledBy` | `close` | S05, M01, M04–M06, M08, M10 |
| `ui/CenterDialog` | `open`, `labelledBy`, `describedBy` | | M07, M09 |
| `ui/AccessKeyInput` | `modelValue`, `error`, `locked`, `lockedText` | `update:modelValue` | LoginView |
| `ui/AvatarPicker` / `AvatarBadge` | `modelValue` / `avatarId`, `size` | `update:modelValue` | Onboarding, Profile / TopBar, ProfileMenu |
| `ui/EmptyState` | `icon`, `text` | | History κ.ά. |
| `ui/Icon`, `ui/LogoMark`, `ui/StepDots` | `name,size,stroke` / `height,wordmark` / `total,current` | | παντού / Splash, SideNav / Onboarding |
| `ui/OfflineBanner`, `ToastHost`, `ProfileMenu`, `DiagnosticsPanel` | (stores) | | App.vue / TopBar |
| `log/NewLogSheet` | `open`, `slot`, `fromSlot` | `close`, `camera` | TodayView |
| `log/SlotChips`, `log/SlotPicker` | `modelValue`, (`onCover`) | `update:modelValue` | S05 / S08, S09 |
| `album/FoodSticker` | `name`, `group`, `size`, `tilt`, `empty` | | Confirm, History, MealDetail |
| `history/MealDetail` | `meal`, `heading` | `deleted` | MealDetailView, HistoryView (πάνελ) |
| `today/*` | π.χ. `MealSlotList {meals, pending}`, `DayCompletePrompt {completed, meals}` | `confirm` (C30) | TodayView |
| `modals/LowConfidence` | `open`, `options` | `pick`, `none` | AnalysisView |
| `modals/NotFoodDetected` | `open`, `face` | `retry`, `text` | Camera, Analysis |
| `modals/CameraPermission` | `open` | `close`, `continue`, `text` | TodayView |

**Styles.** `styles/tokens.css`: CSS custom properties της κατεύθυνσης Β «Άλμπουμ» (`--color-primary #ff5a1f`,
`--color-navy #101c45`, `--color-secondary #b1318e`, `--color-positive #23843a`, χωρίς κόκκινο σφάλματος), τυπογραφία,
radius, breakpoints και dark θέμα μέσω `html[data-theme]`· `html[data-motion]` για reduced motion. `styles/base.css`:
reset και γραμματοσειρές (`public/fonts`). Τα components έχουν `<style scoped>` που διαβάζει μόνο tokens.

## 7. Ροή φωτογραφίας στον browser

1. **S05 `NewLogSheet`**: `me.load(true)`· «Φωτογραφία» ενεργή μόνο αν `photo_status === 'available'`. Πρώτη χρήση →
   M04 `CameraPermission`. Στο desktop επιλογή αρχείου (`?from=file`).
2. **S06 `CameraView`**: `loadFoodGate()` και μετά `loadFaceGate()` (το face gate μοιράζεται το wasm). Αν αποτύχουν
   → «η φωτογραφία δεν είναι διαθέσιμη» (fail-closed). `getUserMedia` → προεπισκόπηση· λήψη (ή αρχείο) → `check()`:
   - `imagePrep.captureSquare` → κεντρικό τετράγωνο ≤ 448 px σε canvas (χωρίς EXIF).
   - `faceGate.hasFace` → πρόσωπο: M05 με `FACE_REJECT_COPY`, **τίποτα δεν στέλνεται**.
   - `foodGate.mayBeFood` → όχι φαγητό: M05, τίποτα δεν στέλνεται.
   - `imagePrep.encodeSquare` → JPEG ≤ 1 MB → `log.setImage(blob)` → `/log/analysis`. Το canvas μηδενίζεται
     (`releaseCanvas`).
3. **S07 `AnalysisView`**: `analyzePhoto(blob)` (raw `image/jpeg`, timeout 25 s) και αμέσως `log.setImage(null)`.
   Επιτυχία → `log.applySuggestions` → S08 · `recognized === false` (gate-only) → S09 με `photoPassed` · χαμηλή
   βεβαιότητα → M06 · 422 → M05 · 403/503 `photo_unavailable` → ουδέτερο κείμενο · timeout → «Άργησε πολύ».
4. **S08 `ConfirmView`** → `POST /meals/confirm` → S11.

```mermaid
flowchart LR
  A["NewLogSheet (S05)\nme.photo_status"] -->|available| B["CameraView (S06)\nloadFoodGate → loadFaceGate"]
  B -->|gates δεν φόρτωσαν| X1["«δεν είναι διαθέσιμη»\nΓράψε / Ψάξε"]
  B --> C["imagePrep.captureSquare\n≤448 px τετράγωνο"]
  C --> D{"faceGate.hasFace"}
  D -->|πρόσωπο| M5a["M05 FACE_REJECT_COPY\n(τίποτα δεν στέλνεται)"]
  D -->|όχι| E{"foodGate.mayBeFood"}
  E -->|όχι φαγητό| M5b["M05\n(τίποτα δεν στέλνεται)"]
  E -->|ίσως φαγητό| F["imagePrep.encodeSquare\nJPEG ≤1 MB → log.image"]
  F --> G["AnalysisView (S07)\nPOST /meals/photo"]
  G -->|suggestions| H["ConfirmView (S08)"]
  G -->|recognized=false| T["TextLogView (S09)"]
  G -->|χαμηλή βεβαιότητα| M6["M06 LowConfidence"]
  G -->|422| M5c["M05"]
  H -->|POST /meals/confirm| S11["SavedView (S11)"]
```

Μοντέλα: `public/models/food_gate/` (`mobilenet_v3_small_browser.onnx` + `food_gate_metadata.json`, pin στο
`foodGatePin.ts`) και `public/models/face_gate/face_detection_yunet_2026may.onnx` (παράμετροι από
`backend/ai_pipeline/vision/face_gate_params.json`, κοινή πηγή με τον server). Τα αντιγράφει το
`scripts/sync_models.sh`· ο SW τα κρατά σε μόνιμο cache μόνο αν ταιριάζει το sha256.

## 8. Diagnostics, feature flags, env

- **Diagnostics**: το `App.vue` καλεί `diag.load()` μετά το login. 404 → σιωπηλά ανενεργά (server με
  `DIAGNOSTICS=false`). Ενεργά → toasts εκκίνησης (βάση, τρόφιμα, φωτογραφία, Krikri), toast ανά στάδιο φωτογραφίας
  (`device()` από CameraView, `server()` από τα `diagnostics` της απάντησης), toast για Krikri στο feedback και για
  τα στάδια του `/ask`, και κουμπί γωνίας `DiagnosticsPanel`.
- **Feature flags**: όλα στον server· το frontend τα ανιχνεύει από απαντήσεις, όχι από ρύθμιση:
  - `ASK_ENABLED=false` → `/ask` επιστρέφει 501 → `chat.disabled = true` → η ChatView δείχνει placeholder.
  - `DIAGNOSTICS` → 200/404 στο `/diagnostics`.
  - Διαθεσιμότητα φωτογραφίας → `GET /me` `photo_status` (`available`/`suspended`/`unavailable`) και 403/503
    `photo_unavailable`.
  - `ALLOW_MEAL_DELETE` → αποτέλεσμα του `DELETE /meals/{id}`.
- **Env του frontend**: καμία `VITE_*` μεταβλητή. Χρησιμοποιείται μόνο το `import.meta.env.PROD` (καταχώρηση SW). Ό,τι
  διαφέρει ανά περιβάλλον έρχεται από το build: sha256 μοντέλων, έκδοση SW, έκδοση ORT (`vite.config.ts`).

## 9. Εκτέλεση, tests, build

```bash
cd frontend
npm ci
npm run dev          # Vite στο :5173, proxy /api → :8000, landing στο /, εφαρμογή στο /app  (ή: make frontend)
npm test             # vitest run
npm run typecheck    # vue-tsc --noEmit
npm run build        # vue-tsc + vite build → dist/ (με dist/sw.js)  (ή: make build-frontend, που τρέχει και sync_models.sh)
npm run preview
PYRAMID_KEY=<κλειδί> node scripts/screenshots.mjs   # Playwright, 360/768/1024/1440 px → frontend/screenshots/
```

Docker: `frontend/Dockerfile` (node:22 build → nginx:1.27 με το `dist/`).

**Tests** (`frontend/tests/`, 5 αρχεία, 95 tests, όλα περνούν στις 2026-12-10):
- `chatStore.test.ts` (5): χαιρετισμός, απάντηση με πηγή, suggestions, 501/429/503, timeout και offline.
- `faceGate.test.ts`: κοινές παράμετροι με τον server, δύο κλίμακες, φόρτωση μία φορά μετά το food gate, fail-closed
  (sha256, offline → retry), μηδενισμός εισόδων, `pillowBilinear` = Pillow.
- `foodGate.test.ts`: `preprocess`, φόρτωση/sha256/timeout/session failure, pin = αντίγραφο git, χωρίς console,
  ανοχή σκορ σε σχέση με τον server.
- `yunet.test.ts` (27): decode σε γνωστές απαντήσεις, fail-closed, `makeInput`, ονόματα εξόδων· golden tests με
  `~/datasets/face_gate_golden` (ίδια απόφαση με cv2/server).
- `sw.test.ts`: διάρκεια ζωής caches, sha256 μοντέλων, έκδοση ORT, metadata μόνο στο SHELL, `/api/` ποτέ.

**Δεν καλύπτονται**: views και components (καμία δοκιμή mount), router guards, `client.ts`, stores `auth`, `meals`,
`log`, `queue`. Τα golden tests εξαρτώνται από τοπικό dataset εκτός repo.

## 10. Κενά, placeholders, ασυνέπειες

**Placeholders / εκτός φάσης**
- **S14 Κάρτες**: `/cards` → `PlaceholderView` με άδειες θέσεις. Το `GET /cards` φορτώνεται μόνο για `CardTeaser` και
  badge· άνοιγμα κάρτας (M03) και κατάλογος δεν υπάρχουν.
- **Παιχνίδι**: δεν υπάρχει κώδικας (καμία διαδρομή, component ή store).
- Κείμενα `[*προς έγκριση]` στο `lib/copy.ts`, HelpSheet, TextLogView («Συνηθισμένα»), PrivacyView (D1/D8/D10),
  AIDisclosure (D10), NotYetOpenView (χωρίς ημερομηνία). «Διόρθωσε» στο S12β και tag «Προπόνηση» στο S05 δεν
  υλοποιούνται. Μερίδα: πάντα `DEFAULT_PORTION = 'medium'`.
- S01 κατάσταση β (λήψη food gate στο splash) εκτός φάσης· το gate φορτώνει στο S06.

**Ασυνέπειες που παρατήρησα**
1. `Me.arm` υπάρχει στον τύπο αλλά δεν διαβάζεται πουθενά. Η ομάδα ελέγχου φαίνεται μόνο μέσω 403
   `not_yet_available`· μετά το `CONTROL_ACCESS_FROM` το frontend δεν διαφοροποιεί καθόλου τα arms.
2. `PlaceholderView` δέχεται ακόμα `tab: 'chat'` και αναφέρει M08 για τον Βοηθό, ενώ το `/chat` πάει πλέον στην
   `ChatView`.
3. `RouteMeta.title` δηλώνεται αλλά δεν χρησιμοποιείται.
4. Ο SW κάνει precache το `/`, που στην παραγωγή είναι η landing (`public/landing`), όχι το app shell.
5. `avatars.ts` χρησιμοποιεί τα παλιά χρώματα (`#F14711`, `#418A4A`) αντί για τα tokens της κατεύθυνσης Β
   (`#ff5a1f`, `#23843a`).
6. `stores/log.ts`: το σχόλιο του `upload` έχει κολλήσει στη γραμμή του `photoPassed`· το `active` είναι απλώς ίσο με
   `items` (κατάλοιπο).
7. Το σχόλιο στο `main.ts` λέει `public/sw.js`, ενώ η πηγή είναι `src/sw/sw.js`.
8. `ui.prefs` αγνοεί σιωπηλά παλιά `textSize`/`reduceMotion` στο localStorage χωρίς να τα σβήνει.
9. Τα 503 δεν έχουν ενιαίο χειρισμό στον client· κάθε view αποφασίζει μόνη της.
