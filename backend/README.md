# PYRAMID backend (Φάση 6)

> Κατάσταση ολόκληρου του project (τι είναι έτοιμο ή δεν έχει υλοποιηθεί): [`docs/project_structure_ai.md`](../docs/project_structure_ai.md).

FastAPI + SQLAlchemy 2 (sync) + Alembic. Προδιαγραφή: [`docs/backend_spec_v1.md`](../docs/backend_spec_v1.md)·
αποφάσεις και ανοιχτά θέματα: [`docs/decisions/2026-11-10_backend.txt`](../docs/decisions/2026-11-10_backend.txt) και
[`docs/decisions/2026-11-12_backend_gaps.txt`](../docs/decisions/2026-11-12_backend_gaps.txt) (κενά backend ↔ mockups).
Κάρτες και πακέτα: [`docs/game/README.md`](../docs/game/README.md).

```
app/
  api/        endpoints (/api/v1/...), docs.py: Swagger UI / OpenAPI
  core/       security (κλειδιά, JWT), audit (append-only), logging (χωρίς σώμα/query/headers), clock, exceptions
  db/         μοντέλα SQLAlchemy (append_only: audit_log, alert_events), session
  schemas/    Pydantic (ό,τι βλέπει το παιδί: ποτέ αριθμοί θρεπτικών ή γραμμάρια)
  services/   λογική: auth, food_catalog, meal, feedback (rule engine + presenter, παραγωγή Krikri στο παρασκήνιο),
              photo_pipeline (prepare → NSFW → face gate → food gate #2 → αναγνώριση), suggestion, card,
              alert (χρονολόγιο), system_status
  jobs/       daily_card_drops (νυχτερινή κατανομή καρτών, αυτόματη «πλήρης ημέρα», job_runs)
alembic/      001 αρχικό σχήμα · 002 meals.client_meal_id · 003 day_status.completed_by · 004 alert_events, job_runs · 005 πίνακες τροφίμων · 006 meal_items.deleted_at
```

## Endpoints (`/api/v1`)

Πλήρης περιγραφή: [`docs/api.md`](../docs/api.md) και το Swagger UI.

| | |
|---|---|
| Χωρίς token | `GET /health` · `GET /clock` · `POST /auth/login` (429 με `Retry-After`· 403 `not_yet_available` / `{"study_ended": true}`) |
| Παιδί | `GET` `PATCH /me` (`photo_status`, `favourite_food`) · `GET /food-groups` · `GET /foods/search?q=&group=` · `GET /foods/{food_id}/about` |
| Γεύματα | `POST /meals/photo` · `POST /meals/text` (προτάσεις με `alternatives`) · `POST /meals/confirm` (idempotent με `client_meal_id`) · `GET /meals` · `DELETE /meals/{meal_id}` · `DELETE /meals/{meal_id}/items/{item_id}` (μόνο σήμερα, αλλιώς `409 meal_locked`) |
| Ημέρες | `GET /days?from=&to=` · `POST /days/{day}/complete` |
| Ανατροφοδότηση, κάρτες | `GET /feedback/today` · `GET /cards` · `POST /cards/{card_id}/open` · `GET /game/state` · `POST /ask` (501) |
| Κονσόλα (κλειδί προσωπικού + TOTP, [`docs/admin_console.md`](../docs/admin_console.md)) | `POST /auth/login` → `POST /auth/staff/totp` · `GET /admin/me` · `GET /admin/alerts?status=&severity=&category=&limit=&offset=` · `GET /admin/alerts/{id}` (χρονολόγιο) · `POST /admin/alerts/{id}/status` · `POST /admin/alerts/{id}/escalate` · `GET /admin/system-status` · μόνο pi: `GET /admin/participants` · `POST /admin/participants/{id}/deactivate` · `GET /admin/withdrawals` |

## Local test with Swagger (development)

There is no demo mode and no demo data (removed 4 December 2026). Locally:

```bash
make db-up && make migrate && make seed      # PostgreSQL in Docker (127.0.0.1:5432) + the real food tables
python scripts/create_participant.py --sex F --age-years 12 --arm intervention   # prints the access key once
cd backend && ENVIRONMENT=development uvicorn app.main:app --reload --no-access-log
```

1. Open <http://localhost:8000/docs> (Swagger UI loads from a CDN: needs internet).
2. `POST /api/v1/auth/login` with the key → **Authorize** → `ChildJWT` → paste the `access_token`.
3. `/me`, `/food-groups`, `/foods/search` (and `?group=legumes`), `/meals/text`, `/meals/confirm` (the examples already
   have today's date and a new `client_meal_id`; a second Execute with the same body → `200`, `created: false`),
   `/days`, `/days/{day}/complete`, `/feedback/today`, `/cards`. `/meals/photo` needs the models
   (`PHOTO_CONTENT_FILTER=real`, `PHOTO_RECOGNIZER=olivegemma`, `make models`); without them it returns `503`.
4. Console: create a **test** staff account with your own authenticator (`make staff-create LABEL=dev-pi ROLE=pi`,
   needs `STAFF_TOTP_KEY` in `.env`, see `docs/admin_console.md`), `POST /api/v1/auth/login` with its key from
   `127.0.0.1` → `mfa_token` → `POST /api/v1/auth/staff/totp` with the 6-digit code → **Authorize** → `AdminJWT` →
   `/admin/system-status` (food rows, `dataset_versions`, jobs, email outbox), `/admin/participants`, `/admin/alerts`.

`make smoke` (`scripts/smoke_test.sh`) runs the same path with `curl` in a temporary database `pyramid_smoke_<timestamp>` (created, migrated, seeded, its own backend and participant, dropped at the end, also on failure); it never touches the development database and fails on any unexpected status.

## Εκκίνηση (ανάπτυξη)

```bash
cp .env.example .env          # στη ρίζα του repo· συμπληρώστε τα μυστικά (≥ 32 χαρακτήρες σε production)
cd backend
alembic upgrade head          # DATABASE_URL από το .env / το περιβάλλον
uvicorn app.main:app --reload --no-access-log
```

Πάντα `--no-access-log`: το access log του uvicorn γράφει το query string (R6). Η εφαρμογή γράφει μία γραμμή JSON
ανά αίτημα (μέθοδος, path, status, διάρκεια, pseudonym_id). Σε production: `docker compose -f docker-compose.yml
-f docker-compose.prod.yml up -d` (ένας worker, `--proxy-headers` μόνο από το `FORWARDED_ALLOW_IPS`).

## Συμμετέχοντες, alerts, κάρτες

```bash
python scripts/create_participant.py --sex F --age-years 12 --arm intervention   # τυπώνει κλειδί ΜΙΑ φορά
python scripts/create_alert.py --participant <pseudonym_id> --kind safety --category disordered_eating
cd backend && python -m app.jobs.daily_card_drops                 # για χθες· --date YYYY-MM-DD για άλλη ημέρα
```

Η νυχτερινή εργασία είναι idempotent (ξανά την ίδια ημέρα = καμία διπλή κάρτα) και αφορά μόνο ενεργούς της ομάδας
παρέμβασης που ήταν ακόμα στη μελέτη την ημέρα-στόχο. Με `COMPLETE_DAY_MODE=auto` σημειώνει πρώτα πλήρη την ημέρα
όσων έχουν ≥ `AUTO_COMPLETE_MIN_MEALS` γεύματα. Κάθε εκτέλεση γράφεται στο `job_runs` και φαίνεται στο
`/admin/system-status`. Προγραμματισμός (π.χ. 03:00): cron ή systemd timer στον host, με
`docker compose exec backend python -m app.jobs.daily_card_drops`.
Τα alerts δημιουργούνται μόνο με το CLI· κάθε δημιουργία και αλλαγή γράφει γεγονός στο χρονολόγιο (`alert_events`).

## Μεταβλητές περιβάλλοντος

Όλες με σχόλια στο [`.env.example`](../.env.example). Οι κυριότερες:

| Μεταβλητή | Προεπιλογή | |
|---|---|---|
| `ENVIRONMENT` | — (**υποχρεωτικό**) | `development` / `test` / `production`. Χωρίς αυτό η εφαρμογή, τα scripts (`create_participant.py`, `create_alert.py`) και η νυχτερινή εργασία δεν ξεκινούν |
| `DATABASE_URL` | — | `postgresql+psycopg://...` (production), `sqlite:///...` (τοπικά) |
| `JWT_SECRET`, `ACCESS_KEY_PEPPER` | — | ≥ 32 χαρακτήρες σε production |
| `STAFF_TOTP_KEY` | — | κλειδί Fernet για τα μυστικά TOTP της κονσόλας (υποχρεωτικό σε production· `docs/admin_console.md`) |
| `ADMIN_ALLOWED_CIDRS` | `127.0.0.1/32,::1/128` | δίκτυα της κονσόλας (στην εγκατάσταση: τα ranges του VPN του ΑΠΘ) |
| `ADMIN_TOKEN_TTL_MINUTES` | 30 | διάρκεια σύνδεσης στην κονσόλα |
| `RISK_AUTO_ALERTS_ENABLED` | `false` | αυτόματα alerts κινδύνου (`data/risk_lexicon.json`)· ενεργό μόνο μετά την έγκριση του λεξικού από τον παιδίατρο |
| `ALERT_EMAIL_ENABLED` | `false` | email για τα alerts (`SMTP_*`, `ALERT_EMAIL_TO`· STARTTLS υποχρεωτικό) |
| `ACCESS_TOKEN_TTL_MINUTES` | 720 | ΠΡΟΣΧΕΔΙΟ |
| `LOGIN_MAX_FAILURES` / `LOGIN_WINDOW_MINUTES` | 30 / 15 | ανά IP, in-memory (ένας worker) |
| `CONTROL_ACCESS_FROM` | κενό | ομάδα ελέγχου: 403 μέχρι αυτή την ημέρα |
| `STUDY_DURATION_DAYS` | 84 | ΠΡΟΣΧΕΔΙΟ· μετά: 403 `{"study_ended": true}` για την ομάδα παρέμβασης |
| `POST_STUDY_ACCESS` | `false` | ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ: πρόσβαση μετά το τέλος της μελέτης |
| `APP_TIMEZONE` | `Europe/Athens` | «σήμερα», ημέρες, νυχτερινή εργασία |
| `PHOTO_RECOGNIZER` / `PHOTO_CONTENT_FILTER` | `none` / `none` | `none` \| `olivegemma` and `none` \| `real`. `real` loads NSFW, face gate and food gate #2 together from `models/` (Docker: `/models`); if one fails, all three are missing (503). No demo values |
| `NSFW_DIR`, `NSFW_THRESHOLD` | `models/nsfw_image_detection`, 0.5 | ΠΡΟΣΧΕΔΙΟ, **μη μετρημένο** |
| `FACE_GATE_DIR`, `FACE_THRESHOLD` | `models/face_gate`, 0.75 | YuNet 2026may· κατώφλι από τον κανόνα του Σταδίου Δ (`docs/decisions/2026-12-01_face_gate.txt`) |
| `FOOD_GATE_METADATA`, `FOOD_GATE_ONNX_DIR`, `SIGLIP_DIR` | `models/…` | το κατώφλι του food gate #2 διαβάζεται **μόνο** από το metadata |
| Pins: `FOOD_GATE_METADATA_SHA256`, `SIGLIP_*`, `NSFW_*`, `FACE_REVISION`, `FACE_MODEL_SHA256` | στον κώδικα | αλλάζουν από env **μόνο** με `ENVIRONMENT=development`· διαφορά με τα αρχεία → 503 |
| `OLIVEGEMMA_DIR`, `_DTYPE`, `_THREADS`, `_TIMEOUT_S`, `_TOPK`, `_INGREDIENTS`, `_SHA256`, `_MAX_QUEUE`, `_PRELOAD` | βλ. `.env.example` | OliveGemma-3B από τοπικό φάκελο, εκτός σύνδεσης· βλ. «OliveGemma τοπικά» |
| `CANDIDATE_PREFIX_MIN` / `CANDIDATE_MIN_RATIO` | 4 / 0.75 | ΠΡΟΣΧΕΔΙΟ: κατώφλια των `alternatives` (ποτέ αυτόματη επιλογή) |
| `API_DOCS` | κενό | Swagger/OpenAPI εκτός production· απαγορεύεται σε production |
| `DATABASE_URL` | dev: `127.0.0.1:5432/pyramid` | τρόφιμα, θρεπτικά, μερίδες, συνώνυμα και label map είναι στη βάση (migration 005, `make seed`)· χωρίς τρόφιμα: `/health` `foods: empty`, 503 `foods_unavailable` |
| `DISPLAY_FOOD_GROUPS_CSV` | `display_food_groups.csv` | ΠΡΟΣΧΕΔΙΟ: ετικέτες, `shown`, σειρά των 16 ομάδων (11 + 5 classification-only, shown=false) |
| `MEAL_BACKDATE_DAYS` | 1 | ΠΡΟΣΧΕΔΙΟ |
| `CARD_PACK_HOUR` | 3 | ΠΡΟΣΧΕΔΙΟ: ώρα (`APP_TIMEZONE`) του νέου πακέτου· ίδια με το cron του `daily_card_drops`. Αν το cron δεν έτρεξε, το χθεσινό πακέτο φτιάχνεται στο πρώτο `GET /cards` |
| `COMPLETE_DAY_MODE` / `AUTO_COMPLETE_MIN_MEALS` | `auto` / 2 | Απόφαση 2026-12-17: η μέρα γίνεται πλήρης μόνη της όταν περάσει με ≥ 2 γεύματα (νυχτερινή εργασία και `GET /days`)· το PWA δεν έχει πια κουμπί δήλωσης. `declared` = μόνο με `POST /days/{day}/complete` |
| `EVALUATION_WINDOW_DAYS` | 7 | ΠΡΟΣΧΕΔΙΟ (ο rule engine θέλει ≥ 3 πλήρεις ημέρες) |
| `LLM_BASE_URL` + `LLM_MODEL` | κενά | Krikri· χωρίς αυτά μόνο σταθερά κείμενα. Το `GET /feedback/today` δεν περιμένει ποτέ το LLM: η παραγωγή γίνεται στο παρασκήνιο και φαίνεται στο επόμενο GET |
| `PRESENTER_TIMEOUT_SECONDS` / `_MAX_ATTEMPTS` / `_RETRY_INTERVAL_SECONDS` / `_MAX_PENDING` | 20 / 3 / 300 / 20 | ΠΡΟΣΧΕΔΙΟ· `docs/decisions/2026-12-01_krikri_presenter_async.txt` |
| `MAX_PHOTO_BYTES` / `PHOTO_MAX_EDGE_PX` | 1048576 / 448 | αυστηρά στον server |
| `PHOTO_REJECT_LIMIT` / `..._WINDOW_HOURS` / `PHOTO_SUSPENSION_HOURS` | 5 / 24 / 24 | ΠΡΟΣΧΕΔΙΟ |
| `FORWARDED_ALLOW_IPS` | `172.28.0.0/24` | από πού εμπιστευόμαστε X-Forwarded-For (ο Nginx)· ποτέ `*` |

## OliveGemma τοπικά (πραγματική αναγνώριση, CPU)

Τα βάρη (`JamesZar/OliveGemma-3B`, 6,07 GB BF16, άδεια Gemma) μπαίνουν στο `models/olivegemma-3b/` (εκτός git· το
`.gitignore` αγνοεί `models/` και `*.safetensors`). Το commit της έκδοσης γράφεται στο `models/olivegemma-3b/REVISION.txt`
και μπαίνει στο audit ως `model_id` (`OliveGemma-3B@<rev>`). Το μοντέλο φορτώνεται **μόνο** από τον τοπικό φάκελο
(`HF_HUB_OFFLINE=1`, `local_files_only=True`, `trust_remote_code=False`): καμία κλήση δικτύου.

```bash
make models                    # weights at their pins (OliveGemma ~5.7 GB)
ENVIRONMENT=development PHOTO_RECOGNIZER=olivegemma PHOTO_CONTENT_FILTER=real uvicorn app.main:app --no-access-log
```

- The photo path needs all four components (NSFW, face gate, food gate #2, recognizer); `/admin/system-status` shows
  `photo_components` as `real` or `missing` for each.
- Φόρτωση στο πρώτο αίτημα (ή στην εκκίνηση με `OLIVEGEMMA_PRELOAD=true`). Αν τα βάρη λείπουν ή το
  `OLIVEGEMMA_SHA256` δεν ταιριάζει: `WARNING` στο log και η φωτογραφία δίνει `503 photo_unavailable`, όχι απόρριψη.
- Ένα inference τη φορά. Με πάνω από `OLIVEGEMMA_MAX_QUEUE` σε αναμονή: `503 {"photo_busy": true}` (δεν μετρά στην
  αναστολή). Timeout (`OLIVEGEMMA_TIMEOUT_S`): απόρριψη με λόγο `recognizer_timeout` μόνο στο audit.
- **Χρόνος:** σε CPU χωρίς AVX-512 (Ryzen 7 3700U, BF16) μετρήθηκαν **~26 λεπτά ανά φωτογραφία** και 7,5 GB RSS
  (16/11/2026, ίδιο top-1 με την T4 του Colab σε 6/6), πολύ πάνω από τον στόχο των λίγων δευτερολέπτων· ο πιλότος
  τρέχει σε GPU του ΑΠΘ. Σε Kaggle T4 (03/12/2026, float16): 2,61 s ανά φωτογραφία, 5,85 GiB VRAM
  (`docs/decisions/2026-12-03_olivegemma_kaggle.md`). Τοπικά βάλε `OLIVEGEMMA_TIMEOUT_S=2400`. Μέτρηση:
  `scripts/bench_olivegemma.py --images <φάκελος> --out <csv> [--results olivegemma_results.csv]` (ελέγχει πρώτα τη
  διαθέσιμη μνήμη· χρειάζονται ≥ 7 GiB).
- The label map (label → `food_id`) is in the database (`olivegemma_label_map`, loaded by `make seed` from
  `data/olivegemma_label_map.csv`, generated by `scripts/build_olivegemma_label_map.py`).

## Tests

```bash
cd backend && python -m pytest -q tests -m "not model"  # όλα (unit, api, integration) χωρίς το πραγματικό μοντέλο
python -m pytest -q tests -m model                      # πραγματικά μοντέλα: food gate, face gate, OliveGemma (λεπτά, ~7 GB)
python -m pytest -s -m model tests/integration/test_face_gate_golden.py tests/integration/test_yunet_cv2_golden.py
                                                        # face gate: golden + ισοδυναμία με cv2 (θέλει pip install -e ".[dev]")
python -m pytest -q tests/integration/test_photo_ephemeral.py   # 1000 uploads, κανένα αρχείο (Κανόνας 7)
```

Τα tests του API τρέχουν με SQLite in-memory και `TestClient`· δεν χρειάζονται `.env` (ορίζουν μόνα τους
`ENVIRONMENT=test`). Tests that need a photo pipeline use the fakes in `tests/fakes.py` (`build_app(fake_photo=True)`).

### Tests σε PostgreSQL (append-only triggers)

Τα triggers του `audit_log` και του `alert_events` ελέγχονται και σε πραγματική PostgreSQL
(`tests/api/test_postgres_triggers.py`, marker `postgres`): `alembic upgrade head` + `alembic check` σε κενή βάση και
μετά `UPDATE`, `DELETE`, `TRUNCATE` με ακατέργαστο SQL, που πρέπει να αποτύχουν. Χωρίς `PG_TEST_URL` τα tests αυτά
παραλείπονται (skip με μήνυμα). Δεν χρειάζεται νέα εξάρτηση: το `psycopg` είναι ήδη στο `pyproject.toml`.

```bash
PW=$(openssl rand -hex 12)
podman run -d --rm --name pyramid_pg_test -e POSTGRES_PASSWORD=$PW -p 127.0.0.1:5433:5432 postgres:16-alpine   # ή docker
export PG_TEST_URL="postgresql+psycopg://postgres:$PW@127.0.0.1:5433/postgres"
cd backend && python -m pytest -q -m postgres tests
podman stop pyramid_pg_test
```

Η βάση του `PG_TEST_URL` πρέπει να είναι **κενή**: αν έχει πίνακες, τα tests αρνούνται να τρέξουν. Ποτέ τη βάση της
μελέτης.
