# Database

PostgreSQL 16 (development: `docker-compose.dev.yml`, `make db-up && make migrate`; production: the `postgres`
service of `docker-compose.yml`). Schema = SQLAlchemy models in `backend/app/db/models/` and Alembic migrations
`001`–`005` in `backend/alembic/versions/`. SQLite is used only by the unit-test suite.

Retention classes:

- **Study data** — pseudonymised participant data, kept for the duration of the study (`docs/gdpr-compliance.md`).
- **Audit** — append-only; never updated or deleted (triggers in PostgreSQL, tested with `make test-postgres`).
- **Reference data** — not personal; replaced as a whole by `make seed` (food tables) and versioned in
  `dataset_versions`.
- **Operational** — not personal; job bookkeeping.

No table holds an image, an image hash, the child's free text, a name, an email or a date of birth.

## Tables

| Table | Columns | Written by | Read by | Class | Migration |
|---|---|---|---|---|---|
| `participants` | id (pseudonym), key_hmac, sex, age_years_at_enrollment, enrollment_date, arm, active, token_version, avatar_id, photo_suspended_until, created_at | `scripts/create_participant.py`; `PATCH /me` (avatar), admin deactivate, photo suspension (`suggestion_service`) | auth, every request with a token, admin | Study data | 001 |
| `meals` | id, participant_id, eaten_on, meal_slot, source, client_meal_id, created_at, deleted_at | `POST /meals/confirm`, `DELETE /meals/{id}` (soft) — `meal_service` | `GET /meals`, feedback, cards | Study data | 001, 002 |
| `meal_items` | id, meal_id, position, food_id, portion, grams, ai_suggested | `meal_service` | as above | Study data | 001 |
| `day_status` | id, participant_id, day, completed, completed_at, completed_by | `POST /days/{day}/complete`; nightly job in `auto` mode | `GET /days`, rule engine (complete days), cards | Study data | 001, 003 |
| `feedback_records` | id, participant_id, as_of, engine_audit, presented, created_at | `feedback_service` (`GET /feedback/today`, Krikri in the background) | `feedback_service` (reuse) | Study data | 001 |
| `card_drops` | id, participant_id, day, rule_id, rule_version, tier, reason, opened_at, created_at | nightly job (`card_service`); `POST /cards/{id}/open` | `GET /cards` | Study data | 001 |
| `alerts` | id, participant_id, kind, category, status, note, created_at, updated_at | `scripts/create_alert.py`, admin status change (`alert_service`) | feedback (open safety alert silences messages), admin | Study data | 001 |
| `alert_events` | id, alert_id, event, from_status, to_status, at | `alert_service` | admin alert timeline | Audit | 004 |
| `job_runs` | id, job, day, started_at, finished_at, status, count | nightly job (`card_service`) | `/admin/system-status` | Operational | 004 |
| `audit_log` | id, ts, participant_id (nullable), event, payload | only `app/core/audit.py` | export by the principal investigator only | Audit | 001 |
| `food_sources` | id, name, version, licence, url, file_sha256, retrieved_at | `make seed` (`app/services/food_data.py`) | food catalog | Reference data | 005 |
| `nutrients` | code, name_en, name_el, unit, source_nutrient_id | `make seed` | food catalog (unit must equal the `efsa_drv.csv` numerator) | Reference data | 005 |
| `foods` | food_id, name_el, name_en, food_group (a `display_food_groups.csv` code: 11 shown or hidden groups + 5 classification-only groups, decision 2026-12-04), source_id → food_sources, source_food_id, is_composite, notes | `make seed` | food catalog: search, text, photo, confirm, rule engine, cards | Reference data | 005 |
| `food_nutrients` | food_id → foods, nutrient_code → nutrients, amount_per_100g (≥ 0) | `make seed` | food catalog → rule engine. **Missing nutrient = no row** (unknown, never 0). Ciqual "< x" values are x/2 (EFSA 2010 middle bound); the CSV column `value_note` marks them and is not loaded | Reference data | 005 |
| `food_portions` | food_id → foods, size (small/medium/large), grams (> 0), method (usda_portion / group_default / multiplier_convention / iuna_percentile; see `docs/decisions/2026-12-04_portion_conventions.txt`), source_id, source_ref | `make seed` | food catalog (grams of a confirmed portion). A food without all three sizes cannot be logged | Reference data | 005 |
| `food_aliases` | id, alias_normalised, food_id → foods, source (name_el / manual / label_map) | `make seed` | `FoodResolver` (text and search) | Reference data | 005 |
| `olivegemma_label_map` | label (normalised English dish name), food_id → foods (nullable: no match), note | `make seed` | OliveGemma recognizer (via the catalog) | Reference data | 005 |
| `dataset_versions` | table_name, file_name, sha256, rows, loaded_at | `make seed` (one row per loaded CSV) | food catalog versions (into the rule-engine audit), `/admin/system-status` | Reference data | 005 |

Reference files still read from CSV (not food composition; see `docs/cleanup_2026-12.md` §0.4): `efsa_drv.csv`,
`efsa_ul.csv`, `food_groups.csv`, `display_food_groups.csv`, the presenter/validator lexicons and the RAG source list.

`meal_items.food_id` has no foreign key to `foods`: confirmed meals must survive a reload of the reference tables.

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
    participants |o--o{ audit_log : "some events"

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
        int id PK
        uuid meal_id FK
        string food_id
        string portion
        float grams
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
