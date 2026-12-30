# Database

PostgreSQL 16 (development: `docker-compose.dev.yml`, `make db-up && make migrate`; production: the `postgres`
service of `docker-compose.yml`). Schema = SQLAlchemy models in `backend/app/db/models/` and Alembic migrations
`001`–`012` in `backend/alembic/versions/`. SQLite is used only by the unit-test suite.

| Migration | What |
|---|---|
| 001 | initial schema, `audit_log` append-only triggers |
| 002 | `meals.client_meal_id` (idempotent confirm) |
| 003 | `day_status.completed_by` |
| 004 | `alert_events` (append-only triggers), `job_runs` |
| 005 | food reference tables, `dataset_versions` |
| 006 | `meal_items.deleted_at` (soft delete, today only; decision 2026-12-10) |
| 007 | `withdrawals`; `alerts.participant_id` nullable (consent withdrawal; decision 2026-12-13) |
| 008 | index `audit_log (participant_id, event, ts)` for the internal counters (decision 2026-12-13) |
| 009 | `staff` (researcher console accounts, mandatory TOTP; decision 2026-12-13, `docs/admin_console.md`) |
| 010 | `alerts.severity / source / blocks_feedback`; `alert_events.actor_role / count`, events `repeat_signal`, `escalated` (automatic risk alerts) |
| 011 | `alert_notifications` (email outbox for alerts) |
| 012 | `help_messages` (child message to the research team), `alert_reads` (read / unread per console account); event `help_message`, email kind `help_message` (decision 2026-12-14) |
| 013 | `participants.favourite_food_id` (decision 2026-12-17) |
| 014 | `card_drops.cards` and nullable `card_drops.tier`: one card pack per day (decision 2026-12-25) |

Retention classes:

- **Study data** — pseudonymised participant data, kept for the duration of the study (`docs/gdpr-compliance.md`).
- **Audit** — append-only; never updated or deleted (triggers in PostgreSQL, tested with `make test-postgres`), not
  even on consent withdrawal. Also operational: a few services read it (see «Who reads `audit_log`»).
- **Reference data** — not personal; replaced as a whole by `make seed` (food tables) and versioned in
  `dataset_versions`.
- **Operational** — not personal; job bookkeeping.
- **Withdrawal record** — `withdrawals`: pseudonym and time only, kept after the participant's data is deleted
  (`docs/withdrawal.md`).

- **Staff accounts** — `staff`: a label (not a name), a role, the key HMAC and the TOTP secret encrypted with
  `STAFF_TOTP_KEY` (Fernet). Disabled, never deleted, so the `staff_id` in audit payloads keeps its meaning.

No table holds an image, an image hash, the child's free text, a name, an email or a date of birth. Email addresses
for alert notifications live only in the settings (`ALERT_EMAIL_TO`), never in the database.

## Tables

| Table | Columns | Written by | Read by | Class | Migration |
|---|---|---|---|---|---|
| `participants` | id (pseudonym), key_hmac, sex, age_years_at_enrollment, enrollment_date, arm, active, token_version, avatar_id, photo_suspended_until, created_at | `scripts/create_participant.py`; `PATCH /me` (avatar), admin deactivate, photo suspension (`suggestion_service`); hard-deleted by `POST /me/withdraw` | auth, every request with a token, admin | Study data | 001 |
| `meals` | id, participant_id, eaten_on, meal_slot, source, client_meal_id, created_at, deleted_at | `POST /meals/confirm`, `DELETE /meals/{id}` (soft, today only) — `meal_service` | `GET /meals`, feedback, cards | Study data | 001, 002 |
| `meal_items` | id (UUID), meal_id, position, food_id, portion, grams, ai_suggested, deleted_at | `meal_service`; `DELETE /meals/{id}/items/{item_id}` (soft, today only). `Meal.items` = only rows with `deleted_at IS NULL` | as above. Every `food_id` here, soft-deleted rows included, is frozen: `make seed` refuses a `foods.csv` without it | Study data | 001, 006 |
| `day_status` | id, participant_id, day, completed, completed_at, completed_by | `POST /days/{day}/complete`; nightly job in `auto` mode | `GET /days`, rule engine (complete days), cards | Study data | 001, 003 |
| `feedback_records` | id, participant_id, as_of, engine_audit, presented, created_at | `feedback_service` (`GET /feedback/today`, Krikri in the background) | `feedback_service` (reuse) | Study data | 001 |
| `card_drops` | id, participant_id, day, rule_id, rule_version, tier (NULL for packs), cards (JSON list with one card id; `[]` = empty pack, NULL = drop from before packs), reason, opened_at, created_at | nightly job (`card_service`); `POST /cards/{id}/open` | `GET /cards`, `GET /game/state` | Study data | 001, 014 |
| `alerts` | id, participant_id (NULL after the participant withdrew), kind, category, severity (high/medium), source (manual/auto), blocks_feedback, status, note (one staff note, never child text), created_at, updated_at | `scripts/create_alert.py`, automatic risk check (`risk_alerts`, only with `RISK_AUTO_ALERTS_ENABLED`), console status change / escalation (`alert_service`); `participant_id` set to NULL on withdrawal | feedback (open alert with `blocks_feedback` silences messages), console | Study data | 001, 007, 010 |
| `alert_events` | id, alert_id, event (created, status_changed, note_updated, repeat_signal, escalated, help_message), from_status, to_status, actor_role (pi/oncall/system; never a label or staff_id), count (repeat_signal only), at | `alert_service` | console alert timeline | Audit | 004, 010 |
| `alert_notifications` | id, alert_id (NULL for the daily summary), kind (new/reminder/daily_summary/help_message), status (pending/sent/failed/skipped), attempts, last_error (exception type and SMTP code only), created_at, sent_at | `alert_service` (new), `app/jobs/alert_notifications.py` (reminders, summary, sending) | the email job; counts in `/admin/system-status` | Operational | 011 |
| `help_messages` | id, participant_id, alert_id, token_jti (unique: one message per support answer), text (≤ 500, **child free text**), created_at | `POST /me/help-message` only, with the `help_token` of a high-risk support answer (`help_messages` service) | `GET /admin/alerts/{id}` only (audit `help_messages_viewed`); the list shows a count | Study data (sensitive; DPIA item, `docs/admin_console.md` §7) | 012 |
| `alert_reads` | alert_id, staff_id (primary key), read_at | `GET /admin/alerts/{id}` (marks read), `POST /admin/alerts/{id}/unread` | `GET /admin/alerts` (`read`) | Operational | 012 |
| `staff` | id, label (unique, ASCII), role (pi/oncall), key_hmac, totp_secret_enc (Fernet), totp_last_step, active, failed_attempts, locked_until, created_at | `scripts/staff.py` (create, reset-totp, disable), login (`staff_service`: lock counter, last TOTP step) | `/auth/login`, `/auth/staff/totp`, every `/admin/*` request (active + role) | Staff accounts | 009 |
| `job_runs` | id, job, day, started_at, finished_at, status, count | nightly job (`card_service`), email job (`alert_notifications`) | `/admin/system-status` (last run per job) | Operational | 004 |
| `audit_log` | id, ts, participant_id (nullable), event, payload | only `app/core/audit.py` | export by the principal investigator; endpoints only the allow-list; internal counters (below) | Audit | 001, 008 |
| `withdrawals` | participant_id (PK, no FK), withdrawn_at | `POST /admin/participants/{id}/withdraw` (`withdrawal_service`); `scripts/apply_withdrawals.py --ids-file` | `GET /admin/withdrawals`, `scripts/apply_withdrawals.py` | Withdrawal record | 007 |
| `food_sources` | id, name, version, licence, url, file_sha256, retrieved_at | `make seed` (`app/services/food_data.py`) | food catalog | Reference data | 005 |
| `nutrients` | code, name_en, name_el, unit, source_nutrient_id | `make seed` | food catalog (unit must equal the `efsa_drv.csv` numerator) | Reference data | 005 |
| `foods` | food_id, name_el, name_en, food_group (a `display_food_groups.csv` code: 11 shown or hidden groups + 5 classification-only groups, decision 2026-12-04), source_id → food_sources, source_food_id, is_composite, notes | `make seed` | food catalog: search, text, photo, confirm, rule engine, cards | Reference data | 005 |
| `food_nutrients` | food_id → foods, nutrient_code → nutrients, amount_per_100g (≥ 0) | `make seed` | food catalog → rule engine. **Missing nutrient = no row** (unknown, never 0). Ciqual "< x" values are x/2 (EFSA 2010 middle bound); the CSV column `value_note` marks them and is not loaded | Reference data | 005 |
| `food_portions` | food_id → foods, size (small/medium/large), grams (> 0), method (usda_portion / group_default / multiplier_convention / iuna_percentile; see `docs/decisions/2026-12-04_portion_conventions.txt`), source_id, source_ref | `make seed` | food catalog (grams of a confirmed portion). A food without all three sizes cannot be logged | Reference data | 005 |
| `food_aliases` | id, alias_normalised, food_id → foods, source (name_el / manual / label_map) | `make seed` | `FoodResolver` (text and search) | Reference data | 005 |
| `olivegemma_label_map` | label (normalised English dish name), food_id → foods (nullable: no match), note; includes the 216 classes of `data/olivegemma_classes.csv`, each with a food | `make seed` | OliveGemma recognizer (via the catalog) | Reference data | 005 |
| `dataset_versions` | table_name, file_name, sha256, rows, loaded_at | `make seed` (one row per loaded CSV) | food catalog versions (into the rule-engine audit), `/admin/system-status` | Reference data | 005 |

Reference files still read from CSV (not food composition; see `docs/cleanup_2026-12.md` §0.4): `efsa_drv.csv`,
`efsa_ul.csv`, `food_groups.csv`, `display_food_groups.csv`, the presenter/validator lexicons and the RAG source list.

`meal_items.food_id` has no foreign key to `foods`: confirmed meals must survive a reload of the reference tables.
Instead food_ids are **frozen** (decision 2026-12-13): `make seed` (`load_food_tables`) refuses, and prints the ids,
when a `food_id` used in `meal_items` (soft-deleted rows included) is missing from the new `foods.csv`. New foods may
be added.

## Who reads `audit_log`

The audit log is the record of what happened (export by the Principal Investigator, `docs/dpia.md`) and is also
read by the app, under rules in `app/core/audit.py` (decision 2026-12-13, item 3), enforced by
`backend/tests/api/test_audit_allow_list.py`:

- **What it holds for the console** (decision 2026-12-13): staff events have `participant_id` NULL and `staff_id` in
  the payload (`staff_login_key_ok`, `staff_login_denied`, `staff_totp_failed`, `staff_locked`, `staff_login_ok`,
  `staff_created`, `staff_totp_reset`, `staff_disabled`); every console action also writes the acting `staff_id`
  (`alert_status_changed`, `alert_escalated`, `participant_deactivated`, `photo_suspension_lifted`,
  `withdrawals_viewed`, `help_messages_viewed {alert_id, staff_id, count}`). `risk_signal {category, severity, source}`
  records each risk-check hit (code + category only); `help_message_sent {alert_id, chars}` records a child message
  (length only). No payload holds a key, a TOTP code or secret, a label, an email address or child text.
- **HTTP endpoints** read only events in `ENDPOINT_READABLE_EVENTS` (`consent_withdrawn`), only through
  `audit.latest_for_endpoint()`. No module in `app/api/` and no script touches `AuditLog` directly. Today no endpoint
  makes such a read (the only one, `/admin/photo-suspensions`, was removed with the console's A05 on 2026-12-23).
- **Never read by an endpoint** (`NEVER_ENDPOINT_EVENTS`): model output and screening — `photo_processed`,
  `text_processed`, `suggestion_outcome`, `photo_rejected`, `screening_rejected`.
- **Internal, not exposed** (`INTERNAL_READERS`): services that read audit rows to decide something and return no row
  or payload to anyone:

| Service | Events | Why |
|---|---|---|
| `suggestion_service` | `photo_rejected` | photo rejection limit → suspension (`PHOTO_REJECT_LIMIT` in `PHOTO_REJECT_WINDOW_HOURS`) |
| `ask_service` | `ask` | Βοηθός daily limit (`ASK_MAX_PER_DAY`) |
| `feedback_service` | `feedback_generation` | LLM generation retries / back-off per message and day |
| `analysis_audit` | `photo_processed`, `text_processed` | during `POST /meals/confirm`: finds the analysis by `analysis_id` (rows without participant) to write `suggestion_outcome`; nothing is returned |
| `risk_alerts` | `risk_signal` | medium risk signals of a category in `RISK_MEDIUM_WINDOW_DAYS` → automatic alert at `RISK_MEDIUM_THRESHOLD` (only with `RISK_AUTO_ALERTS_ENABLED`; decision 2026-12-13, `docs/admin_console.md`) |

The four counters filter `participant_id = ? AND event = ? AND ts` (range); index `ix_audit_log_participant_event_ts`
(migration 008) serves them (EXPLAIN checked on PostgreSQL in `test_postgres_triggers.py`).

## Consent withdrawal

`POST /admin/participants/{id}/withdraw` (console, role pi; decision 2026-12-22, `docs/withdrawal.md`): one transaction appends `consent_withdrawn {staff_id}` to `audit_log`, inserts the
`withdrawals` row, hard-deletes the participant's rows in `meal_items`, `meals`, `day_status`, `feedback_records`,
`card_drops`, `help_messages` and `participants`, and sets `alerts.participant_id` to NULL. `audit_log` and `alert_events` are not
touched. `make apply-withdrawals` (`scripts/apply_withdrawals.py`) repeats the deletion for every id in `withdrawals`
and **must run after every database restore**.

## How the food tables are built

```
data/raw/ (gitignored downloads, sha256 in data/sources.csv)
  + data/food_selection.csv (hand-curated) + data/portion_group_defaults.csv (Prolepsis 2014)
      --scripts/build_food_tables.py-->  data/food_sources.csv, nutrients.csv, foods.csv, food_nutrients.csv,
                                         food_portions.csv, food_aliases.csv, docs/food_tables_report.md
      --scripts/build_olivegemma_label_map.py-->  data/olivegemma_label_map.csv
      --make seed (scripts/seed_database.py)-->  PostgreSQL (one transaction, dataset_versions)
```

`make food-tables` reruns both build scripts (needs the downloads and `pip install -e "backend[build]"`);
`make seed` needs only `DATABASE_URL` and the generated CSV files, and does nothing when `dataset_versions` already
matches every file. The rules (nutrient mapping by name, unit conversions, vitamin A as EFSA retinol equivalents,
portion methods) are in the docstring of `scripts/build_food_tables.py`.

## How foods are read

`app/services/food_catalog.py`: `CatalogStore` reads the food tables into an in-memory catalog and rebuilds it when
`dataset_versions` changes, so `make seed` takes effect without restarting. With no loggable foods, `/health` reports
`"foods": "empty"` and text, search and photo return `503 {"foods_unavailable": true}`; there is no built-in list.

## Entity–relationship diagram

```mermaid
erDiagram
    participants ||--o{ meals : logs
    meals ||--o{ meal_items : contains
    participants ||--o{ day_status : declares
    participants ||--o{ feedback_records : receives
    participants ||--o{ card_drops : earns
    participants ||--o{ alerts : "may have"
    alerts ||--o{ alert_events : timeline
    alerts |o--o{ alert_notifications : "email outbox"
    alerts ||--o{ help_messages : "child message"
    participants ||--o{ help_messages : writes
    alerts ||--o{ alert_reads : "read by"
    staff ||--o{ alert_reads : reads
    participants |o--o{ audit_log : "some events"
    participants |o..o| withdrawals : "pseudonym only (no FK)"

    food_sources ||--o{ foods : provides
    food_sources |o--o{ food_portions : "portion source"
    foods ||--o{ food_nutrients : "per 100 g"
    nutrients ||--o{ food_nutrients : measures
    foods ||--o{ food_portions : "small/medium/large"
    foods ||--o{ food_aliases : "also called"
    foods |o--o{ olivegemma_label_map : "label maps to"
    meal_items }o..o| foods : "food_id (no FK)"

    participants {
        uuid id PK
        string key_hmac
        string sex
        int age_years_at_enrollment
        date enrollment_date
        string arm
    }
    meal_items {
        uuid id PK
        uuid meal_id FK
        string food_id
        string portion
        float grams
        datetime deleted_at
    }
    withdrawals {
        uuid participant_id PK
        datetime withdrawn_at
    }
    foods {
        string food_id PK
        string name_el
        string food_group
        string source_id FK
        string source_food_id
    }
    food_nutrients {
        string food_id PK
        string nutrient_code PK
        float amount_per_100g
    }
    food_portions {
        string food_id PK
        string size PK
        float grams
        string method
    }
    dataset_versions {
        string table_name PK
        string sha256
        int rows
        datetime loaded_at
    }
```
