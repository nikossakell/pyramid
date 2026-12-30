# Δομή του frontend του PYRAMID

Περιγραφή του `frontend/` όπως είναι σήμερα (κλάδος `frontend-optimizations`, 2026-12-10, μετά τις διορθώσεις της
`docs/decisions/2026-12-10_portion_and_deletion.txt`). Ο κώδικας είναι η πηγή αλήθειας·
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
`__FACE_GATE_SHA256__`, `__ORT_VERSION__`, `__GAME_ASSETS__` (αρχεία του παιχνιδιού: αποθηκεύονται μόνο μετά την πρώτη
επίσκεψη στο `/cards`, `lib/gameOffline.ts`). Καταχωρείται στο `main.ts` μόνο όταν `import.meta.env.PROD`. Manifest:
`public/manifest.json`, εικονίδια στο `public/icons/`.

## 2. Δέντρο του `frontend/src`

```
src/
├── main.ts                 createApp + Pinia + router, CSS, καταχώρηση SW (μόνο PROD)
├── App.vue                 κέλυφος: SideNav (expanded), OfflineBanner, RouterView, Toast, HelpSheet, M09, Diagnostics, DevPanel· flush ουράς
├── router/index.ts         διαδρομές, beforeEach → authGuard (ή, για /admin/*, lazy admin/guard), onError → S20β, installApiHandlers
├── router/guard.ts         authGuard (token / onboarding), χωρίς router και browser, ώστε να ελέγχεται σε tests
├── api/                    λεπτά modules ανά resource πάνω από τον client
│   ├── client.ts           fetch wrapper: /api/v1, Bearer, ApiError, 401/403/429, 503 → ένα detail, timeout
│   ├── auth.ts             POST /auth/login (token παιδιού ή, για κλειδί προσωπικού, {mfa_required, mfa_token})
│   ├── me.ts               GET/PATCH /me, POST /me/help-message
│   ├── meals.ts            /meals, /days, /meals/photo, /meals/text, /meals/confirm, DELETE γεύματος/τροφίμου·
│   │                       τύποι, MEAL_SLOTS, PORTIONS, canDeleteMeal
│   ├── foods.ts            /food-groups, /foods/search
│   ├── feedback.ts         GET /feedback/today
│   ├── cards.ts            GET /cards, POST /cards/{id}/open, GET /game/state
│   ├── ask.ts              POST /ask (Βοηθός), timeout 300 s
│   └── diagnostics.ts      GET /diagnostics και τύποι σταδίων
├── admin/                  κονσόλα ερευνητών (Απόφαση 2026-12-13, docs/admin_console.md): ΜΟΝΟ lazy chunks
│   ├── session.ts          συνεδρία κονσόλας (Pinia `console-session`): token σε μνήμη + sessionStorage `console.session`,
│   │                       προειδοποίηση 2' πριν τη λήξη, αυτόματη έξοδος· POST /auth/staff/totp
│   ├── api.ts              fetch για /api/v1/admin/* με το token της κονσόλας (401 → έξοδος, X-Total-Count)
│   ├── guard.ts            φύλακας ρόλων (oncall: A01–A03· pi: όλα)
│   ├── copy.ts             κείμενα της κονσόλας [*προς έγκριση], κατηγορίες [*SOP]
│   ├── console.css         ουδέτερη εμφάνιση, responsive (κινητό: πίνακες → κάρτες κάτω από 720 px, 16 px, στόχοι ≥ 44 px·
│   │                       μενού σε μία γραμμή με οριζόντια κύλιση, snap, το επιλεγμένο στο κέντρο: ConsoleLayout)
│   └── ConsoleLayout.vue, AlertsView.vue (A01), AlertDetailView.vue (A02), SystemStatusView.vue (A03),
│       WithdrawalsView.vue (A06)
├── stores/                 Pinia (βλ. §4): auth, me, meals, log, queue, ui, chat, diagnostics, game
├── views/                  μία οθόνη ανά διαδρομή (βλ. §3)· views/game/: Door, Levels, MyCards, Battle
├── game/                   Fridge Fight (docs/game/README.md): engine, play, render/, economy, data/*.json, assets/
├── components/
│   ├── album/FoodSticker.vue      «αυτοκόλλητο» τροφίμου (εικονίδιο ομάδας ή αρχικό)
│   ├── dev/DevPanel.vue           εργαλείο ανάπτυξης (DEV ή DIAGNOSTICS): συρτάρι δεξιά με κουμπιά μόνο για το frontend
│   ├── game/                      PackPanel (κουμπί και χρόνος), PackOpener + PackWrapper (M03), CardTile, CardDetail, DeckPicker, GameManual, ManualButton
│   ├── history/MealDetail.vue     S12β περιεχόμενο + M07 διαγραφή (σελίδα και πάνελ)
│   ├── log/                       NewLogSheet (S05), SlotChips, SlotPicker, PortionChoice (μερίδα στο S08)
│   ├── mascot/                    Ταπ (docs/mascot.md): TapMascot.vue (inline SVG + CSS), tapStates.ts (καταστάσεις,
│   │                              χρονισμοί, tapChips, showsTap), tapRandom.ts (shouldBeClumsy(rng)), tapArt.ts (πρόσωπα, props)
│   ├── modals/                    M01 HelpSheet, M04 CameraPermission, M05 NotFoodDetected, M06 LowConfidence,
│   │                              M08 AIDisclosure, M09 SessionExpired, M10 LeaveStudyInfo
│   ├── today/                     C11 MealSlotList, C12 FoodGroupSummary, C13 WeekDots, C14 FeedbackMessage,
│   │                              C17 CardTeaser, C30 DayCompletePrompt
│   └── ui/                        βασικά δομικά (βλ. §6), avatars.ts (8 avatars → avatar_01…08), iconPaths.ts (τα
│                                  εικονίδια 24×24 του Icon.vue, κοινά με τα εικονίδια ομάδων του Ταπ)
├── composables/useBreakpoint.ts   compact <600 · medium 600–1023 · expanded ≥1024 (matchMedia, κοινό state)
├── lib/
│   ├── copy.ts             κείμενα προς έγκριση (PRIVACY_PHOTO_COPY, PHOTO_UNAVAILABLE_COPY, κείμενα 503, MEAL_LOCKED_COPY …)
│   ├── serviceMessages.ts  detail ενός 503 → ουδέτερο κείμενο (serviceMessage, isServiceUnavailable)
│   ├── jwt.ts              subjectOf: το `sub` του JWT χωρίς επαλήθευση (ιδιοκτήτης της ουράς offline)
│   ├── accessKey.ts        μορφή κλειδιού πρόσβασης (Crockford, ίδια με τον server): normalizeAccessKey, isValidAccessKey
│   ├── project.ts          PROFILE_MENU, συνεργαζόμενα ιδρύματα και πηγές (κοινά για ProfileMenu, AppFooter, AboutView)
│   ├── pageTransition.ts   διακριτική εναλλαγή σελίδων (View Transitions API· χωρίς υποστήριξη ή με reduced motion: καμία κίνηση)
│   ├── gameDev.ts          εντολές του DevPanel προς τη μάχη
│   ├── gameOffline.ts      precacheGame: ζητά από τον SW τα αρχεία του παιχνιδιού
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

Εκτός `src/`: `public/` (landing στο `/` με πραγματικές οθόνες της εφαρμογής στο `landing/shots/`, `partners/` λογότυπα, `models/` για τα δύο .onnx + metadata, fonts, icons, manifest),
`tests/` (vitest· `tests/helpers/browser.ts`: localStorage / window στη μνήμη· `tests/helpers/dom.ts` για jsdom), `scripts/screenshots.mjs` (Playwright σε 4 πλάτη), `Dockerfile` (build → nginx), `vite.config.ts`.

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
| `/cards` | cards | game/DoorView | S14 πόρτα (+ M03 πακέτο) | |
| `/cards/levels` | cards-levels | game/LevelsView | S14 πίστες | |
| `/cards/mine` | cards-mine | game/MyCardsView | S14 οι κάρτες μου | |
| `/cards/play/:level` | cards-play | game/BattleView | S15 τράπουλα και μάχη | |
| `/profile` | profile | ProfileView | S17 | |
| `/privacy` | privacy | PrivacyView | S18 | |
| `/about` | about | AboutView | — | «Το έργο»: ιδρύματα, λογότυπα, πηγές |
| `/study-ended` | study-ended | StudyEndView | S19 | ✓ |
| `/error` | error | ErrorView | S20β | ✓ |
| `/not-yet` | not-yet | NotYetOpenView | S21 | ✓ |
| `/admin` | — | redirect → `console-alerts` (κέλυφος `admin/ConsoleLayout`) | κονσόλα | ✓ (`meta.console`) |
| `/admin/alerts` | console-alerts | admin/AlertsView | A01 Ειδοποιήσεις (pi, oncall) | ✓ (`meta.console`) |
| `/admin/alerts/:id` | console-alert | admin/AlertDetailView | A02 Λεπτομέρεια (pi, oncall) | ✓ (`meta.console`) |
| `/admin/system` | console-system | admin/SystemStatusView | A03 Κατάσταση συστήματος (pi, oncall) | ✓ (`meta.console`) |
| `/admin/withdrawals` | console-withdrawals | admin/WithdrawalsView | A06 Ανακλήσεις (pi): χειροκίνητη ανάκληση = διαγραφή, ιστορικό | ✓ (`meta.console`) |
| `/:pathMatch(.*)*` | — | redirect → `/app` | | |

A04 δεν υπάρχει (dpia.md:65).

**Guards.**
- `router.beforeEach` → `authGuard` (`router/guard.ts`): συνδεδεμένος στο `/login` → `today` ή `onboarding`· public → περνά· χωρίς έγκυρο token
  (`auth.isLoggedIn`: token και `expiresAt` στο μέλλον) → `login`· χωρίς `onboarded` → `onboarding`.
- `study_ended` και ομάδα ελέγχου **δεν** ελέγχονται στον router. Τα χειρίζεται ο API client σε οποιαδήποτε απάντηση:
  403 `{"study_ended": true}` → logout + `me.clear()` + `/study-ended`· 403 `not_yet_available` → `/not-yet` (ο server
  το δίνει στην ομάδα ελέγχου πριν το `CONTROL_ACCESS_FROM`). 401 με token → `auth.expire()` → M09.
- `router.onError` (π.χ. αποτυχία φόρτωσης chunk) → `/error`.
- **Κονσόλα** (`meta.console`): το `beforeEach` φορτώνει lazy το `admin/guard.ts` αντί για το `authGuard`. Χωρίς συνεδρία
  κονσόλας → `login`· ρόλος χωρίς δικαίωμα → `console-alerts`. Ο server ελέγχει ξανά δίκτυο, token και ρόλο σε κάθε
  αίτημα. Η είσοδος είναι η ίδια S02: κλειδί προσωπικού → βήμα 6ψήφιου κωδικού στην ίδια οθόνη, σε ξεχωριστό
  ναυτικό πάνελ («Το κλειδί είναι σωστό», «Βήμα 2 από 2», 6 κουτιά ψηφίων πάνω από ένα input με `inputmode="numeric"`,
  `autocomplete="one-time-code"`, αντίστροφη μέτρηση, αυτόματη υποβολή στα 6 ψηφία)· λάθος κωδικός, κλείδωμα (429), λήξη βήματος (5' ή
  `mfa_expired` → πίσω στο κλειδί). Το `admin/session.ts` φορτώνεται μόνο μετά από σωστό κωδικό.
- Η εφαρμογή του παιδιού δεν έχει σύνδεσμο, κείμενο ή στατικό import της κονσόλας (`tests/console.test.ts`)· το entry
  chunk έχει μόνο τη διαδρομή `/admin` και τα lazy imports. Το token της κονσόλας δεν μπαίνει ποτέ σε localStorage ή
  σε κλειδί `pyramid.*`· ο service worker δεν αποθηκεύει ποτέ `/api/v1/admin/*` και `/api/v1/auth/staff/*`
  (`tests/sw.test.ts`).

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
  S04 --> S14["/cards S14"] --> S15["/cards/play/:level S15"]
  S04 --> S17["/profile S17"] --> S18["/privacy S18"]
  API{{"API client"}} -.->|403 study_ended| S19["/study-ended S19"]
  API -.->|403 not_yet_available| S21["/not-yet S21"]
  API -.->|401| M09["M09 → /login"]
  S02 -->|κλειδί προσωπικού + κωδικός| A01["/admin/alerts A01"] --> A02["/admin/alerts/:id A02"]
  A01 --> A03["/admin/system A03"]
  A01 -->|pi| A06["/admin/withdrawals A06"]
```

Στο expanded (≥1024) το `App.vue` δείχνει `SideNav` σε κάθε μη-public οθόνη εκτός της κάμερας· σε compact/medium κάθε
view βάζει μόνο του `TopBar` και `BottomNav`. Η σελίδα κυλά ολόκληρη· η `TopBar` (με ελαφριά σκιά) και το `BottomNav`
είναι **sticky** (2026-12-14). Στο S13 η γραμμή «Μιλάς με AI» κολλά κάτω από την TopBar, η φόρμα πάνω από το BottomNav,
και κάθε νέο μήνυμα κυλά ομαλά στο τέλος (χωρίς κίνηση με μειωμένη κίνηση).

Χωρίς «πηδήματα» πλάτους: `html { scrollbar-gutter: stable }` (η μπάρα κύλισης δεν αλλάζει το πλάτος όταν μια οθόνη
μακραίνει), οι τοπικές γραμματοσειρές φορτώνουν με `preload` και το app κάνει mount αφού έρθουν (το πολύ 800 ms,
`main.ts`): η Extra Condensed είναι πολύ στενότερη από τη γραμματοσειρά του συστήματος. Μπάρες κύλισης native αλλά
διακριτικές παντού (`base.css`: λεπτές, ημιδιάφανες, `--scrollbar-thumb`).

## 4. State (Pinia)

| Store | Τι κρατά | Πού μένει |
|---|---|---|
| `auth` | `token`, `expiresAt`, `onboarded`, `sessionExpired` (M09)· `login/logout/expire/markOnboarded`. Έξοδος ή είσοδος **άλλου** συμμετέχοντα (`sub` ≠ `queue.owner`, π.χ. αδέρφια σε ένα κινητό): `forgetChild()` = `chat.reset()` + `me.clear()` (και `pyramid.favourite_food`) + `log.start()` | localStorage: `pyramid.token`, `pyramid.token_expires_at`, `pyramid.onboarded`. Το κλειδί πρόσβασης ποτέ |
| `me` | `/me` (`arm`, `avatar_id`, `photo_status`)· `favouriteFood` | `me` στη μνήμη· `pyramid.favourite_food` σε localStorage (δεν στέλνεται στον server) |
| `meals` | γεύματα εβδομάδας (+ εύρη του S12), ημέρες, ομάδες, feedback, κάρτες | μνήμη + cache `pyramid.cache.v1` σε localStorage για offline S04δ· σβήνει στο logout |
| `log` | πρόχειρη καταγραφή: slot, ημέρα, source, `analysis_id`, `client_meal_id`, items (με `portion`), κείμενο, `image` (Blob) | **μόνο μνήμη**· η εικόνα μηδενίζεται πάντα μέσα στο `analyzeImage()` (S07) |
| `queue` | ουρά offline επιβεβαιώσεων και ιδιοκτήτης (`sub` του JWT) | localStorage `pyramid.queue.v1`, `pyramid.queue.owner` |
| `ui` | θέμα, `online`, toasts, `helpOpen`, `reduceMotion` | `pyramid.prefs` (μόνο `theme`· παλιά πεδία σβήνονται μία φορά) |
| `chat` | μηνύματα Βοηθού, suggestions, `pending`, `timedOut`, `disabled`· στο μήνυμα υποστήριξης `helpToken` / `help` (πλαίσιο μηνύματος προς την ομάδα, `sendHelp`) | μόνο μνήμη (χάνεται στην ανανέωση, στην Έξοδο και στην είσοδο άλλου παιδιού) |
| `game` | κάρτες και ανοιχτές πίστες (server), τράπουλα, καπάκια, ήττες, σίγαση, πακέτα που περιμένουν `open` | localStorage `pyramid.game.v1.<sub>` ανά συμμετέχοντα |
| `diagnostics` | `/diagnostics`, ίχνος τελευταίας φωτογραφίας / ερώτησης / feedback | μόνο μνήμη |
| `console-session` (`admin/session.ts`, lazy) | token κονσόλας, `role`, `expiresAt`, `warning`, `ended` | μνήμη + **sessionStorage** `console.session` (κλείνει με την καρτέλα). Ποτέ localStorage, ποτέ `pyramid.*`. Κλειδί και κωδικός TOTP ποτέ |

**IndexedDB δεν χρησιμοποιείται πουθενά.** Η Cache Storage χρησιμοποιείται μόνο από τον service worker (app shell και
μοντέλα, ποτέ `/api/`).

**Ουρά offline (`stores/queue.ts`).** Μόνο καταγραφές από αναζήτηση (`source = 'manual'`)· κείμενο και φωτογραφία θέλουν
server. Το `ConfirmView` καλεί `queue.enqueue({body, names, groups})` όταν η αποστολή αποτύχει offline. Το `App.vue`
καλεί `queue.flush()` στο mount, σε κάθε `online` και μετά από κάθε νέα είσοδο. Το flush στέλνει με τη σειρά
`POST /meals/confirm` με το ίδιο `client_meal_id` (idempotent): 422/409 → αφαιρείται + toast «Αυτή η καταγραφή δεν
στάλθηκε…» (από το ίδιο το store)· οποιοδήποτε άλλο σφάλμα σταματά το flush και κρατά την εγγραφή. Το `MealSlotList`
δείχνει τις εκκρεμείς ως «σε αναμονή αποστολής», με κουμπί που τις αφαιρεί μόνο από τη συσκευή (`queue.remove`).

**Συνεδρία και δεδομένα στη συσκευή.** Έξοδος: σβήνει token, cache (`pyramid.cache.v1`) και ουρά. Λήξη σύνδεσης (401,
M09): σβήνει token και cache, **κρατά** την ουρά. Στην είσοδο `queue.claim(sub)`: ίδιος συμμετέχων → η ουρά μένει και
στέλνεται· άλλος → σβήνεται με toast. Η ανατροφοδότηση της cache δείχνεται μόνο την ίδια ημέρα (`feedbackOn`)· χθεσινή
ποτέ, ούτε εκτός σύνδεσης, γιατί ο έλεγχος ανοιχτού safety alert γίνεται μόνο στον server (DPIA §7.8).

**Ανάκληση συγκατάθεσης (Αποφάσεις 2026-12-13 και 2026-12-22, `docs/withdrawal.md`).** ΟΧΙ από την εφαρμογή του
παιδιού: χωρίς κουμπί, διάλογο ή οθόνη. Το M10 λέει ότι τη διαγραφή την κάνει η ερευνητική ομάδα. Ο Κύριος Ερευνητής την
κάνει χειροκίνητα στο A06 της κονσόλας (`POST /admin/participants/{id}/withdraw`: κωδικός, τικ ότι υπάρχει αίτημα,
τελικό `confirm` με τον κωδικό). Μετά, το επόμενο αίτημα του παιδιού παίρνει `401` → M09.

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
  · 429 → `retryAfter` (LoginView: κλείδωμα).
- 503 → ένα `detail`: `photo_unavailable`, `photo_busy`, `foods_unavailable`, `ask_busy`, αλλιώς `service_unavailable`.
  Το `lib/serviceMessages.ts` δίνει ένα ουδέτερο κείμενο ανά detail (πίνακας στο `docs/api.md`)· το χρησιμοποιούν
  `AnalysisView`, `chat` store, `SearchView`, `TextLogView`, `ConfirmView`.
- Οι handlers εγκαθίστανται στο `router/index.ts` (`installApiHandlers`).

| Endpoint | Συνάρτηση | Καλείται από |
|---|---|---|
| `POST /auth/login` | `auth.login` | `stores/auth` ← `LoginView` |
| `GET /me` | `getMe` | `stores/me.load` ← Splash, Login, Onboarding, Today, NewLogSheet, Analysis, Profile |
| `PATCH /me` | `updateMe` | `stores/me.setAvatar` ← Onboarding, Profile |
| `GET /meals` | `listMeals` | `stores/meals.loadToday/loadRange` ← Today, Search, Confirm, History, MealDetailView (items με `item_id`) |
| `GET /days` | `listDays` | `stores/meals` (ίδιοι) |
| `POST /days/{day}/complete` | `completeDay` | `stores/meals.completeToday` ← TodayView (C30) |
| `POST /meals/photo` | `analyzePhoto` | `stores/log.analyzeImage` ← `AnalysisView` |
| `POST /meals/text` | `analyzeText` | `TextLogView` |
| `POST /meals/confirm` | `confirmMeal` | `ConfirmView`, `stores/queue.flush` |
| `DELETE /meals/{id}` | `deleteMeal` | `stores/meals.deleteFromMeal` ← `components/history/MealDetail` (M07, μόνο σήμερα) |
| `DELETE /meals/{id}/items/{item_id}` | `deleteMealItem` | `stores/meals.deleteFromMeal` ← `MealDetail` (ανά τρόφιμο, μόνο σήμερα) |
| `GET /food-groups` | `getFoodGroups` | `stores/meals` |
| `GET /foods/search` | `searchFoods` | `SearchView` |
| `GET /feedback/today` | `getFeedbackToday` | `stores/meals.loadToday` |
| `GET /cards` | `listCards` | `stores/meals.loadToday` (CardTeaser, badge), `stores/game.refresh` |
| `POST /cards/{id}/open` | `openCard` | `stores/game.flush` ← PackOpener |
| `GET /game/state` | `getGameState` | `stores/game.refresh` |
| `POST /ask` | `askQuestion` | `stores/chat.ask` ← `ChatView` |
| `GET /diagnostics` | `getDiagnostics` | `stores/diagnostics.load` ← `App.vue` (μετά το login), DiagnosticsPanel |

## 6. Components και styles

**Views** (`src/views/`) = μία ανά διαδρομή, φορτώνουν δεδομένα μέσω stores και πλοηγούν. **Components** = χωρίς
δική τους διαδρομή. Τα κυριότερα επαναχρησιμοποιούμενα:

| Component | Props | Emits | Χρήση |
|---|---|---|---|
| `ui/AppButton` | `variant` (primary/secondary/ghost/destructive), `loading`, `disabled` | (native click) | παντού |
| `ui/TopBar` | `title`, `back`, `avatar`, `tone` (cover/dark/light), `backTo`· slots `row`, default | | 23 views/components |
| `ui/BottomNav` | `active`, `badge` | | Today, History, Chat, Profile, Door (Κάρτες) |
| `ui/SideNav` | `active: NavKey` | | `App.vue` (expanded) |
| `ui/BottomSheet` | `open`, `title`, `dismissible`, `tone` (default/help: μόνο χρώματα), `closeButton`, `labelledBy`, `placement` (auto/drawer) | `close` | S05, M01, M04–M06, M08, M10, DevPanel (drawer) |
| `ui/CenterDialog` | `open`, `labelledBy`, `describedBy`, `initialFocus` (selector που παίρνει την εστίαση) | | M07, M09 |
| `ui/AccessKeyInput` | `modelValue`, `error`, `locked`, `lockedText` | `update:modelValue` | LoginView |
| `ui/AvatarPicker` / `AvatarBadge` | `modelValue` / `avatarId`, `size` | `update:modelValue` | Onboarding, Profile / TopBar, ProfileMenu |
| `ui/EmptyState` | `icon`, `text` | | History κ.ά. |
| `ui/AppFooter` | | | Today, History, Categories, Profile, Privacy, Door, About· όχι σε καταγραφή, Βοηθό, μάχη |
| `ui/Disclosure` | `title`, `startOpen` | | GameManual (πτυσσόμενες ενότητες με κίνηση ύψους) |
| `ui/Icon`, `ui/LogoMark`, `ui/StepDots` | `name,size,stroke` / `height,wordmark` / `total,current` | | παντού / Splash, SideNav / Onboarding |
| `ui/OfflineBanner`, `ToastHost`, `ProfileMenu`, `DiagnosticsPanel` | (stores) | | App.vue / TopBar |
| `log/NewLogSheet` | `open`, `slot`, `fromSlot` | `close`, `camera` | TodayView |
| `log/SlotChips`, `log/SlotPicker` | `modelValue`, (`onCover`) | `update:modelValue` | S05 / S08, S09 |
| `log/PortionChoice` | `modelValue: Portion`, `label` | `update:modelValue` | ConfirmView (S08, ανά τρόφιμο) |
| `album/FoodSticker` | `name`, `group`, `size`, `tilt`, `empty` | | Confirm, History, MealDetail |
| `history/MealDetail` | `meal`, `heading`· expose `openDelete`, `canDelete` | `deleted` | MealDetailView, HistoryView (πάνελ) |
| `today/*` | π.χ. `MealSlotList {meals, pending}`, `DayCompletePrompt {completed, meals}` | `removeQueued` (C11), `confirm` (C30) | TodayView |
| `modals/LowConfidence` | `open`, `options` | `pick`, `none` | AnalysisView |
| `modals/NotFoodDetected` | `open`, `face` | `retry`, `text` | Camera, Analysis |
| `modals/CameraPermission` | `open` | `close`, `continue`, `text` | TodayView |
| `mascot/TapMascot` | `state` (idle/save/empty/waiting/offline/newCard/bye), `groups`, `size`, `variant` (full/mark) | `done` | Saved (S11), Today (S04 κενή μέρα), Analysis (S07), NewLogSheet (S20α), StudyEnd (S19), Chat (S13, σήμα)· ΠΟΤΕ σε βοήθεια, ασφάλεια, ανάκληση, είσοδο, κονσόλα (docs/mascot.md) |

**Styles.** `styles/tokens.css`: CSS custom properties της κατεύθυνσης Β «Άλμπουμ» (`--color-primary #ff5a1f`,
`--color-navy #101c45`, `--color-secondary #b1318e`, `--color-positive #23843a`, χωρίς κόκκινο σφάλματος), τυπογραφία,
radius, breakpoints και dark θέμα μέσω `html[data-theme]`· `html[data-motion]` για reduced motion. `styles/base.css`:
reset και γραμματοσειρές (`public/fonts`). Ταπ: `--tap-lid` / `--tap-ink` / `--tap-chip` δείχνουν σε υπάρχοντα tokens,
`--tap-body` είναι το μόνο νέο χρώμα· μπάρα «Μιλάς με AI»: `--color-ai-bar` / `--color-on-ai-bar` (9.4:1, ίδια σε όλα τα θέματα). Τα components έχουν `<style scoped>` που διαβάζει μόνο tokens· και τα
χρώματα των avatars (`avatars.ts`) είναι `var(--color-…)`.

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
3. **S07 `AnalysisView`**: `log.analyzeImage()` → `analyzePhoto(blob)` (raw `image/jpeg`, timeout 25 s)· η εικόνα
   μηδενίζεται στο `finally` (επιτυχία, σφάλμα, ακύρωση). Επιτυχία → `log.applySuggestions` → S08 · `recognized ===
   false` (gate-only) → S09 με `photoPassed` · χαμηλή βεβαιότητα → M06 · 422 → M05 · 403 `photo_unavailable` και κάθε
   503 → ουδέτερο κείμενο (`serviceMessage`) · timeout → «Άργησε πολύ».
4. **S08 `ConfirmView`**: μερίδα ανά τρόφιμο (`PortionChoice`, προεπιλογή μεσαία) → `POST /meals/confirm` → S11.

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
- **DevPanel** (2026-12-22): κουμπί «Dev» κάτω δεξιά, μόνο στο `npm run dev` ή με `DIAGNOSTICS=true`, ποτέ στην κονσόλα.
  Συρτάρι δεξιά (`BottomSheet placement="drawer"`, η παλιά θέση του M01, που είναι πια modal στο expanded) με κουμπιά
  που αλλάζουν μόνο την κατάσταση του frontend: καταστάσεις και emotes του Ταπ (save «πέφτει το φαγητό», clumsy,
  newCard, bye, empty, waiting, offline), «Το γεύμα καταγράφηκε» (S11 με ενδεικτικές ομάδες, χωρίς αποθήκευση), νέο
  μήνυμα Βοηθού, M01, M09, toasts, εκτός σύνδεσης, θέμα. Καμία κλήση στο API.
- **Feature flags**: όλα στον server· το frontend τα ανιχνεύει από απαντήσεις, όχι από ρύθμιση:
  - `ASK_ENABLED=false` → `/ask` επιστρέφει 501 → `chat.disabled = true` → η ChatView δείχνει placeholder.
  - `DIAGNOSTICS` → 200/404 στο `/diagnostics`.
  - Διαθεσιμότητα φωτογραφίας → `GET /me` `photo_status` (`available`/`suspended`/`unavailable`) και 403/503
    `photo_unavailable`.
  - Διαγραφή: χωρίς ρύθμιση (το `ALLOW_MEAL_DELETE` αφαιρέθηκε)· μόνο σημερινά γεύματα, ο server απαντά `409 meal_locked`.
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

**Tests** (`frontend/tests/`, 16 αρχεία, 207 tests, όλα περνούν στις 2026-12-13). Οι περισσότερες τρέχουν σε Node με
`tests/helpers/browser.ts` (localStorage, `navigator.onLine`, `window` στη μνήμη)· οι δοκιμές mount δηλώνουν
`// @vitest-environment jsdom` και χρησιμοποιούν `@vue/test-utils` και `tests/helpers/dom.ts` (`matchMedia`):
- `components.test.ts` (mount): PortionChoice (radio, βελάκια, ετικέτα)· MealDetail (διαγραφή μόνο σήμερα, M07,
  Άκυρο, προειδοποίηση όταν η πλήρης ημέρα θα μείνει με < 2 τρόφιμα, μερίδα μόνο κείμενο).
- `guard.test.ts`: δημόσιες, χωρίς token, ληγμένο token, χωρίς onboarding, συνδεδεμένος στο `/login`.
- `console.test.ts` (mount): S02 με κλειδί προσωπικού (βήμα κωδικού με `inputmode`/`autocomplete`, επιτυχία → A01 με
  token μόνο στο sessionStorage, λάθος κωδικός, κλείδωμα, λήξη βήματος με 401 και με χρόνο, κλειδί παιδιού χωρίς
  αλλαγή)· συνεδρία (επαναφορά, προειδοποίηση και έξοδος στη λήξη, 401 → έξοδος, Έξοδος)· ρόλοι (φύλακας, πλοήγηση
  oncall / pi)· A01 (κωδικός + κατηγορία, φίλτρα, σελίδες, ανανέωση 60 s)· A02 (μόνο ρόλος στο χρονολόγιο, «Ανέλαβα»,
  «Κλείσιμο», κλιμάκωση)· A06 ανάκληση· κανένα στατικό import ή κείμενο της κονσόλας στην εφαρμογή του παιδιού.
- `client.test.ts`: Bearer, JSON / raw JPEG, 401 → M09, 403 study_ended / not_yet_available, 429 Retry-After,
  timeout / offline → status 0, 204.
- `stores.test.ts`: auth (login, logout, expire), meals (cache, offline, clear), log (εικόνα ξεχνιέται), queue (σειρά,
  ίδιο κλειδί, 422/409 με toast, άλλο σφάλμα σταματά, offline).
- `portion.test.ts`: προεπιλογή medium, μερίδα πρότασης, σώμα, ουρά· κανένας δρόμος αλλαγής μερίδας μετά την αποθήκευση.
- `mealDelete.test.ts`: διαγραφή μόνο σήμερα, τρόφιμο / τελευταίο τρόφιμο, 409 meal_locked, 404, offline, ουρά,
  πλήρης ημέρα που ξαναγίνεται μη πλήρης (από το `/days`).
- `serviceMessages.test.ts`: 503 → detail → κείμενο.
- `localData.test.ts`: M09 σβήνει cache και κρατά ουρά, ίδιος / άλλος συμμετέχων, χθεσινή ανατροφοδότηση κρυφή.
- `cleanups.test.ts`: χρώματα avatars από tokens, παλιές προτιμήσεις.
- `chatStore.test.ts` (5): χαιρετισμός, απάντηση με πηγή (στην οθόνη πίσω από κουμπί «i», `mascotChat.test.ts`), suggestions, 501/429/503 (busy / μη διαθέσιμος), timeout και offline.
- `faceGate.test.ts`: κοινές παράμετροι με τον server, δύο κλίμακες, φόρτωση μία φορά μετά το food gate, fail-closed
  (sha256, offline → retry), μηδενισμός εισόδων, `pillowBilinear` = Pillow.
- `foodGate.test.ts`: `preprocess`, φόρτωση/sha256/timeout/session failure, pin = αντίγραφο git, χωρίς console,
  ανοχή σκορ σε σχέση με τον server.
- `yunet.test.ts` (27): decode σε γνωστές απαντήσεις, fail-closed, `makeInput`, ονόματα εξόδων· golden tests με
  `~/datasets/face_gate_golden` (ίδια απόφαση με cv2/server).
- `mascot.test.ts` (mount): `shouldBeClumsy(rng)` (υπογραφή, συχνότητα 1/6 με seed), ίδια αντίδραση για κάθε φαγητό,
  εικονίδια (διακριτά, ≤ 3, σειρά καταλόγου), σώμα σταθερό σε όλες τις καταστάσεις, χρονισμοί save / αδέξιος / υπόλοιπες,
  skip, μειωμένη κίνηση (και `change`), aria-hidden, χωρίς ήχο ή νέα εξάρτηση.
- `mascotEmotes.test.ts` (mount): peek, cooldown 2 s, ζάλη, σσσ, μπάλα 1/50, μάτια με hover, κανένα emote σε one-shot /
  μειωμένη κίνηση / σήμα, καμία κλήση δικτύου, αποθήκευση ή αλλαγή store.
- `mascotPlacement.test.ts` (mount): S11 (ομάδες σε σειρά καταλόγου, πλοήγηση χωρίς αναμονή), S04 κενή μέρα, S07, S20α,
  S19· ο Ταπ εισάγεται μόνο από τις εγκεκριμένες οθόνες, ποτέ σε HelpSheet, ανάκληση, είσοδο, κονσόλα.
- `mascotChat.test.ts` (mount): S13 σήμα + «Ταπ · βοηθός PYRAMID», ετικέτα AI, χαιρετισμός, μπάρα (κείμενο, αντίθεση
  ≥ 4.5:1 και στα δύο θέματα), placeholder, σκέψη, `support` / `sensitive` χωρίς Ταπ.
- `game*.test.ts`: μηχανή, δεδομένα, οικονομία, οθόνες, κανόνες προϊόντος, ισορροπία και των 84 πιστών με bot
  (`gameBalance.a–d`), αγώνας refresh / open και πληκτρολόγιο (`gameReview`).
- `sw.test.ts`: αρχεία του παιχνιδιού μόνο μετά το `/cards`· precache του app shell (`/app`, όχι `/`), εκκίνηση εκτός σύνδεσης, διάρκεια ζωής caches, sha256
  μοντέλων, έκδοση ORT, metadata μόνο στο SHELL, `/api/` ποτέ (ούτε `/api/v1/admin/*`, `/api/v1/auth/staff/*` και η σελίδα `/admin`).

**Δεν καλύπτονται**: οι views και τα υπόλοιπα components (υπάρχουν πια `@vue/test-utils` και jsdom, δοκιμές mount
μόνο για PortionChoice και MealDetail), stores `me`, `diagnostics`. Τα golden tests εξαρτώνται από τοπικό dataset εκτός repo.

## 10. Κενά, placeholders, ασυνέπειες

**Placeholders / εκτός φάσης**
- **Παιχνίδι**: κείμενα `[*…]` στο `GAME` του `lib/copy.ts` περιμένουν έγκριση. Δεν έχει δοκιμαστεί σε κινητά.
- Κείμενα `[*προς έγκριση]` στο `lib/copy.ts`, HelpSheet, TextLogView («Συνηθισμένα»), PrivacyView (D1/D8/D10),
  AIDisclosure (D10), NotYetOpenView (χωρίς ημερομηνία), κείμενα 503 και `meal_locked`. Tag «Προπόνηση» στο S05 δεν
  υλοποιείται. Επεξεργασία γεύματος δεν θα υπάρξει (Απόφαση 2026-12-10): μερίδα μόνο στο S08, διόρθωση = διαγραφή
  σήμερα και νέα καταγραφή.
- S01 κατάσταση β (λήψη food gate στο splash) εκτός φάσης· το gate φορτώνει στο S06.

**Ασυνέπειες**
1. `Me.arm` υπάρχει στον τύπο αλλά δεν διαβάζεται πουθενά. Η ομάδα ελέγχου φαίνεται μόνο μέσω 403
   `not_yet_available`· μετά το `CONTROL_ACCESS_FROM` το frontend δεν διαφοροποιεί καθόλου τα arms. (ανοιχτό)

Διορθώθηκαν στις 10/12/2026 (ήταν τα σημεία 2–9 της πρώτης έκδοσης): `PlaceholderView` μόνο για Κάρτες·
`RouteMeta.title` αφαιρέθηκε· ο SW κάνει precache το `/app`· avatars από tokens· σχόλια `main.ts` / `stores/log.ts` και
το κατάλοιπο `active`· `ui.prefs` σβήνει τα παλιά πεδία· ενιαίος χειρισμός 503.

