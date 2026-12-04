# Cleanup, real data and working database (December 2026)

Running log for `docs/ai_prompts/2026-12-04_cleanup.md` (was `PYRAMID_cleanup_prompt.md` at the root) (target Mon 2026-12-07). Branch `cleanup-real-data` (to be created from
`30a7462`; creating it was blocked by the session's permissions, see the end of each phase).

## §0 Inventory (2026-12-04, no changes)

### 0.1 Demo code paths and data

| Item | Where | Action (Phase) |
|---|---|---|
| `DEMO_MODE` setting, `photo_demo_components`, demo guards | `backend/app/config.py` (19 refs), `backend/app/main.py` (startup warnings, `has_demo` refusal in production) | Remove (3) |
| `PHOTO_CONTENT_FILTER=demo`, `PHOTO_RECOGNIZER=demo` | `backend/app/config.py`, `.env.example` | Allowed values become `none \| real` and `none \| olivegemma` (3) |
| `DemoNsfwFilter`, `DemoFaceGate`, `DemoBrightnessFilter`, `DemoRecognizer` | `backend/app/services/photo_pipeline.py` | Move fakes the tests need under `backend/tests/`; delete from app (3) |
| `is_demo` attributes and `component_kind` / `has_demo` / pipeline `kind` = demo/mixed | `photo_pipeline.py`, `system_status.py`, `schemas/admin.py`, filter classes (`is_demo = False`) | Simplify to real/missing (3) |
| `is_demo` column and `has_demo` of the food table | `backend/app/services/food_catalog.py`, `main.py` | Disappears with foods in the DB (1, 2) |
| `data/demo_foods.csv` (24 rows), `data/demo_food_aliases.csv` (34 rows) | read by `config.py` defaults, `main.py`, `food_catalog.py`, `scripts/bench_olivegemma.py`, `scripts/demo_backend.sh`, `.env.example`; 5 + 3 test files | Delete (2) |
| `data/olivegemma_label_map.csv` (59 rows) | targets are demo `food_id`s; read by `config.py`, `vision/olivegemma.py`, `bench_olivegemma.py` | Regenerate against real foods (2) |
| `scripts/seed_demo.py`, `scripts/demo_backend.sh`, `make demo` | `Makefile:72-73`; `api/docs.py` (Swagger text refers to the demo), `api/me.py` and `services/alert_service.py` docstrings | Delete; rewrite the Swagger text (3) |
| Tests that set `DEMO_MODE=True` or use demo filters/recognizer | `tests/api/conftest.py`, `test_cards_admin.py`, `test_config.py`, `test_demo_seed.py`, `test_me_health.py`, `test_photo_components.py`, `test_photo_text.py`, `tests/integration/test_photo_bypass.py`, `test_photo_ephemeral.py`, `tests/unit/test_content_filter.py`, `test_face_gate.py` | Rewrite with fakes under `backend/tests/` (3); `test_demo_seed.py` deleted with `seed_demo.py` |
| Not demo code paths (named "demo", synthetic inputs only) | `scripts/demo_assessment.py`, `demo_evaluation.py`, `demo_rules.py`, `demo_presentation.py`, `demo_krikri.py`: manual rule-engine / presenter checks on synthetic days; they do not read demo foods or `DEMO_MODE` | Keep; note only (docstrings still say "run from nutriscan/") |

### 0.2 Stubs (only docstring + `TODO: implement`): 28 files

| File | Decision | Why |
|---|---|---|
| `ai_pipeline/config.py`, `ai_pipeline/pipeline.py` | delete | Configuration is `app/config.py`; orchestration is `app/services/photo_pipeline.py` |
| `ai_pipeline/rag/rag_qa.py` | keep (future) | `/ask`; tracked in `docs/project_structure_ai.md` §6 |
| `ai_pipeline/text/krikri_text_extractor.py` | delete | The deterministic extractor is in use; LLM extraction is not planned for the pilot |
| `ai_pipeline/vision/olivegemma_client.py` | delete | Unused; the implementation is `vision/olivegemma.py` |
| `app/api/game.py`, `app/api/webhooks.py`, `app/schemas/game.py`, `app/services/game_service.py` | delete | Unity is dropped; the game will be a JavaScript framework later |
| `app/schemas/ask.py` | delete | `api/ask.py` (501) does not use it |
| `app/services/notification_service.py` | delete | No notification channel is designed |
| `app/jobs/scheduler.py` | delete | Scheduling is cron / systemd timer on the host (`backend/README.md`) |
| `app/jobs/safety_monitoring.py` | keep (future) | Automatic risk detection; paediatrician decision pending |
| `scripts/build_olivegemma_label_map.py` | implement (2) | Label map against real foods |
| `scripts/seed_database.py` | implement (2) | `make seed` |
| `scripts/download_models.py` | implement (3) | `make models` |
| `scripts/export_pilot_data.py` | keep (future) | Audit export rules (`docs/dpia.md` §7) |
| `scripts/train_food_gate.py` | delete | Training ran on Kaggle; not reproducible here; models are frozen |
| `scripts/load_efsa_data.py` | delete | `efsa_drv.csv` / `efsa_ul.csv` are curated files |
| `scripts/load_usda_foods.py` | delete | Replaced by `scripts/build_food_tables.py` (2) |
| `scripts/generate_synthetic_users.py` | delete | Not needed; tests build their own participants |
| `scripts/ingest_efsa_pdfs.py` | delete | `make rag` will call `scripts/ingest_rag_sources.py` (3) |
| `tests/conftest.py` | delete | Empty; fixtures live in `tests/api/conftest.py` |
| `tests/e2e/test_user_journey.py` | delete | Replaced by `scripts/smoke_test.sh` (4) |
| `tests/integration/test_card_drop_job.py`, `test_meal_logging.py`, `test_rag_qa.py`, `test_recommendation_flow.py` | delete | Covered by `tests/api/test_cards_admin.py`, `test_meals.py`, `test_feedback*.py`; RAG QA does not exist |

### 0.3 Unneeded or stray files

| File | Tracked | Action (Phase 3) |
|---|---|---|
| `game/unity_project/`, `game/webgl_build/` (only `.gitkeep`) | yes | Delete; keep `game/README.md` (JavaScript framework later) |
| `app/api/webhooks.py` (Unity) | yes | Delete |
| `ai_pipeline/vision/olivegemma_client.py` | yes | Delete |
| 7 placeholder notebooks (`notebooks/0[1-8]_*.ipynb`, ~0.5 KB each) | yes | Delete; keep `krikri_kaggle_v2.ipynb`, `krikri_kaggle_v3a.ipynb` |
| `eval.txt`, `eval_review_current.csv`, `eval_review_filtered.csv`, `inspect_filters.txt`, `inspect.tsx` | yes | Delete (`eval_review_*.csv` contain source excerpts) |
| `frontend/pnpm-lock.yaml`, `frontend/pnpm-workspace.yaml` | yes | Delete (npm + `package-lock.json`). Note: `pnpm-workspace.yaml` is what makes Vite treat `frontend/` as the workspace root; check `server.fs.allow` after removal |
| `backend/models/` (`README.md` + 3 `.gitkeep`) | yes | Delete with the Docker change (3.6); the `llm` service of `docker-compose.yml` mounts it for the Krikri `.gguf` |
| `ml_data/` (3 `.gitkeep`, empty) | yes | Delete; drop the `ml_data/**` rules from `.gitignore` |
| `scripts/convert_food_gate_tfjs.sh` (TF.js / `food_gate.h5`, obsolete) | yes | Delete; also the `food-gate` optional deps (tensorflow, tensorflowjs) in `backend/pyproject.toml` |
| `*.orig`, `*.rej`, tracked `__pycache__`/`.pyc` | none | – |
| `PYRAMID_cleanup_prompt.md` (repo root) | no | Committed in 17e9f44; moved to `docs/ai_prompts/2026-12-04_cleanup.md` (follow-ups) |

### 0.4 Data files actually read by code

| File | Rows | Read by (app / scripts) | Tests | Action |
|---|---|---|---|---|
| `cdc_bmi_lms.csv` | 439 | **nobody** | 0 | Remove (no height/weight collected) |
| `nasem_eer_2023.csv` | 28 | **nobody** | 0 | Remove (no energy target in the app) |
| `greek_foods.csv`, `usda_foods.csv` | 0 | nobody | 0 | Remove (replaced by the build pipeline) |
| `food_aliases.csv` | 0 | `config.py`, `bench_olivegemma.py`, `demo_backend.sh` | 3 | Replaced by generated `food_aliases.csv` (2) |
| `demo_foods.csv`, `demo_food_aliases.csv` | 24 / 34 | see 0.1 | 5 / 3 | Delete (2) |
| `display_food_groups.csv` | 11 | `api/foods.py`, `feedback_service.py`, `config.py` | 4 | Keep as CSV |
| `food_groups.csv` | 20 | rule engine, presenter, validator, catalog, cards | 6 | Keep. The 11 display codes are a subset; the 9 others (`leafy_greens`, `oily_fish`, `citrus`, …) appear only as message hints, never as a food's group, so `foods.food_group` ∈ 11 display codes is consistent with the code |
| `efsa_drv.csv` | 320 | rule engine, catalog, feedback, cards | 10 | Keep as CSV (reference data; moving is not trivial: the rule engine loads it directly) |
| `efsa_ul.csv` | 48 | named only in a comment/enum of `rule_engine/models.py` | 0 | Keep (reference); note it is not loaded |
| `message_templates_el.csv`, `nutrient_names_el.csv`, `validator_lexicon_el.csv` | 6 / 10 / 122 | presenter / validator | 1–2 | Keep (not touched) |
| `olivegemma_label_map.csv` | 59 | `vision/olivegemma.py` | 2 | Regenerate (2), then into the DB (1) |
| `rag_sources.csv`, `rag_eval_questions.csv` | 11 / 23 | RAG, system status | 2 / 0 | Keep |

### 0.5 Current database

Tables (SQLAlchemy models, Alembic `001`–`004`; tests use SQLite):

| Table | Columns | Migration |
|---|---|---|
| `participants` | id, key_hmac, sex, age_years_at_enrollment, enrollment_date, arm, active, token_version, avatar_id, photo_suspended_until, created_at | 001 |
| `meals` | id, participant_id, eaten_on, meal_slot, source, client_meal_id, created_at, deleted_at | 001, 002 |
| `meal_items` | id, meal_id, position, food_id, portion, grams, ai_suggested | 001 |
| `day_status` | id, participant_id, day, completed, completed_at, completed_by | 001, 003 |
| `feedback_records` | id, participant_id, as_of, engine_audit, presented, created_at | 001 |
| `card_drops` | id, participant_id, day, rule_id, rule_version, tier, reason, opened_at, created_at | 001 |
| `alerts` | id, participant_id, kind, category, status, note, created_at, updated_at | 001 |
| `alert_events` | id, alert_id, event, from_status, to_status, at | 004 |
| `job_runs` | id, job, day, started_at, finished_at, status, count | 004 |
| `audit_log` | id, ts, participant_id, event, payload | 001 |

**Foods are not in the database.** `app/services/food_catalog.py` loads `FOODS_CSV` (`demo_foods.csv`: nutrients and the
three portion weights per row), `FOOD_ALIASES_CSV`, `efsa_drv.csv`, `food_groups.csv` and `display_food_groups.csv`
into memory at start-up; `meal_items.food_id` is a plain text column without a foreign key. The OliveGemma label map
is read from CSV by `vision/olivegemma.py`.

### 0.6 Contradictions with the prompt

None that blocks Phase 1. Notes: (a) creating the branch was blocked by permissions, so work continues in the working
tree; (b) `foods.food_group` restricted to the 11 display groups matches today's data (see 0.4).

## §1 PostgreSQL as the real database (done 2026-12-04)

**Development database.** `docker-compose.dev.yml`: service `db` (postgres:16-alpine), `127.0.0.1:5432` only, named
volume `pyramid_dev_pgdata`; `deploy/postgres-dev/01_test_database.sql` creates the empty `pyramid_test` database for
the trigger tests. `Makefile`: `db-up`, `db-down`, `db-reset` (refuses with `ENVIRONMENT=production`; defined, never
run here), `migrate` (venv, default the dev database), `test-postgres`. `.env.example`: documented default
`DATABASE_URL` = the dev database.

**Food tables (migration `005_food_tables`).** `food_sources`, `nutrients`, `foods`, `food_nutrients`, `food_aliases`,
`food_portions`, `olivegemma_label_map`, `dataset_versions`; models in `backend/app/db/models/food.py`.
Loader `backend/app/services/food_data.py`: one transaction replaces all food tables, checks units against
`efsa_drv.csv`, groups against the 11 display groups, references, duplicates, ranges; records sha256 per CSV.

**App reads foods from the database.** `app/services/food_catalog.py`: `build_catalog` + `CatalogStore` (rebuilds when
`dataset_versions` changes; foods without all three portion sizes are excluded and counted). Removed settings
`FOODS_CSV`, `FOOD_ALIASES_CSV`, `OLIVEGEMMA_LABEL_MAP_CSV`. Empty or unmigrated food tables: the app starts,
`/health` returns `"foods": "empty"`, endpoints that need foods return `503 {"foods_unavailable": true}`. OliveGemma
receives the label map and foods on each catalog reload (`set_foods`). `/admin/system-status` gained `foods`
(rows, loggable, excluded) and `dataset_versions`; `foods_is_demo` was removed. The nightly card job builds the catalog
from the database. Kept as CSV: `display_food_groups.csv`, `food_groups.csv`, `efsa_drv.csv`, `efsa_ul.csv` (the rule
engine loads them directly; moving them is not trivial).

**Tests.** Test foods are fixtures `backend/tests/fixtures/fixture_*.csv` (source «TEST FIXTURE — not real values»),
loaded into the test database by `tests/api/conftest.py::seed_fixture_foods` (done here, earlier than Phase 2.8,
because Phase 1 must pass). `scripts/seed_demo.py` converts the demo CSVs into the food tables until Phase 3 removes it.
New tests: loader rejections (17 cases), missing nutrient → no row, incomplete portions → excluded, reload without
restart, empty tables → 503 and `foods: empty`, recognizer follows the catalog.
Docs: `docs/database.md` (tables, writers, readers, retention class, Mermaid ER).

**Verified (2026-12-04).** Backend `pytest -m "not model"`: 933 passed, 11 skipped. Frontend: 90 passed, build OK.
`make test-postgres`: 11 passed (includes the `screening_rejected` sequence test pending since 2026-11-28).
`alembic check`: clean. Loader and catalog also checked on a scratch PostgreSQL database (24 foods, 240 nutrient rows,
72 portions, 59 labels; reload idempotent; CHECK constraint enforced), dropped afterwards.

**Open.** Frontend shows a generic error for `503 foods_unavailable` (no frontend change was forced). `bench_olivegemma.py`
now reads foods from the database (needs `make seed`).

## §2 Real food tables (done 2026-12-04)

**Sources** (`data/sources.csv`: name, version, licence, URL, file, sha256, date; raw files in gitignored `data/raw/`):
USDA FoodData Central SR Legacy 2018-04 (CC0); USDA Foundation Foods 2026-04-30 (CC0; recorded, not used by the
current selection; the 2026-10-29 package has no food/nutrient/portion files); CoFID 2021 Excel (OGL v3.0; the CoFID
API, CC BY-NC-SA, is not used); Prolepsis 2014 national dietary guide for children (portions, Tables 22–25).
Local DNS did not resolve `*.nal.usda.gov`; the USDA zips were downloaded with DNS-over-HTTPS (approved by the
researcher).

**Food groups (decision `docs/decisions/2026-12-04_food_groups_classification.txt`).** Five classification-only
groups: `refined_grains`, `potatoes`, `sweets_snacks`, `sugary_drinks`, `fats_oils`; shown=false, ΠΡΟΣΧΕΔΙΟ, not in
ENCOURAGED_GROUPS, no keywords. Reason: refined grains must not be rewarded as whole grains, and common foods must be
loggable. The presentation lexicon skips groups without keywords, so the validator word lists are unchanged and no
template, prompt, card or hint can name them. Loops over groups checked: `card_rules` (ENCOURAGED_GROUPS only),
`fiber_rules` hint (fixed 4 groups), `feedback_service._food_groups_today` and the confirm response (shown=true
only), `templates.render_fallback` (lexicon groups only), `safety_validator` (lexicon stems only). Proof:
`tests/api/test_extra_food_groups.py` (same meals → same messages, food_groups_today, rule decisions and cards with the
group files before and after; nutrients of a refined_grains food count; no label ever appears). `/food-groups` returns
16 groups (5 more with shown=false).

**Selection.** `data/food_selection.csv` (the only hand-written food list): 188 foods, all 16 groups, every food behind
the previous OliveGemma labels, common Greek adolescent foods. USDA SR Legacy item by closest description; CoFID only for
dishes USDA lacks (moussaka, pastitsio, Greek salad, okra Greek, cabbage rolls, soutzoukakia, spaghetti bolognese,
lasagne, dolmades, tzatziki, taramasalata, houmous, falafel, baklava, pitta kebabs, pork skewer, doner meat, halloumi,
breakfast cereals). Greek names written here, each pointing to a source food ID. Dishes with no source:
`data/missing_dishes.csv` (23, e.g. φασολάδα, γεμιστά, σπανακόπιτα, τυρόπιτα, κεφτέδες); no recipe was invented.

**Build.** `scripts/build_food_tables.py` (rules in its docstring; `make food-tables`) checks each raw file's sha256,
maps nutrients by name from each source's own nutrient table, converts units explicitly (kJ/kcal→MJ, mg→g), writes
no row for a missing value (CoFID "N"), 0 for CoFID "Tr", and writes `docs/food_tables_report.md`.
Deviations from the prompt, on purpose:
- Vitamin A is EFSA retinol equivalents (µg RE), not USDA RAE: the rule engine compares with EFSA DRVs in µg RE and
  RAE counts carotenoids at half. USDA: retinol + β-carotene/6 + (α-carotene + β-cryptoxanthin)/12, all four required;
  CoFID: its "Retinol Equivalent" column (same definition).
- Folate (DFE) only from USDA: CoFID gives total folate, so CoFID foods have no folate row (reported).
- Fibre from CoFID is "AOAC fibre" (same method as USDA total dietary fibre), not NSP.
The rule engine reads 11 nutrients in total (energy + the 10 above), all mapped.

**Portions** (`food_portions.csv`, method always set): a curated USDA household unit (medium; small/large 0.5×/1.5×),
else the Prolepsis reference portion of the food's `portion_class` (range: lower / midpoint / upper; single value:
0.5× / 1× / 1.5×; ml → g with the food's own USDA cup weight), else USDA small/medium/large item sizes. The 0.5×/1.5×
multipliers are a PYRAMID convention (ΠΡΟΣΧΕΔΙΟ, dietitian). Four classes come from other rows of the same tables
because WHO 2006 gives none: poultry 80 g (Australia 2013), casserole 195 g (New Zealand 2012), breakfast cereal 30 g
and porridge 120 g (Australia 2013). `iuna_percentile` is reserved, not filled.
Result: see the addendum below (179 of 188 loggable after the fixes of commit 2).


**Aliases** (`food_aliases.csv`, 389): `name_el` + plain Greek synonyms (`manual`), no brands; an alias shared by two
foods stops the build. Ambiguous words listed in the report, not used: σουβλάκι, τοστ, γεμιστά, πίτα, χόρτα, τυρί,
τυρί τοστ, κεφτέδες, λουκάνικο χωριάτικο.

**Label map.** `scripts/build_olivegemma_label_map.py` regenerates `data/olivegemma_label_map.csv` (label, food_id,
note): 337 labels, 30 without a food (29 labels of dishes in `missing_dishes.csv`, plus "grilled sardines" because only canned
sardines are in the selection). OliveGemma's own 216-category list is not in the model files, so the vocabulary is the
previous labels plus the labels named in the selection.

**Seed.** `scripts/seed_database.py` (`make seed`): needs only `DATABASE_URL`, loads the 7 generated CSVs in one
transaction, records `dataset_versions`, does nothing when every sha256 already matches, refuses fixtures. Run on the
dev PostgreSQL: 188 foods, 1991 nutrient rows, 534 portions, 389 aliases, 337 labels; second run "already up to date".

**Demo foods removed.** `data/demo_foods.csv`, `data/demo_food_aliases.csv` deleted; `scripts/seed_demo.py` now loads
the real tables (until Phase 3 deletes it); `docs/architecture.md` and `docs/project_structure_ai.md` updated.
Historical records that mention them (`docs/backend_spec_v1.md`, `docs/decisions/2026-11-10_backend.txt`,
`docs/decisions/2026-12-01_eval_v3a.txt`) are left as written.

**Dependencies.** `openpyxl==3.1.5` as the build-only extra `backend[build]` (not in the runtime image).

**Tests.** `tests/unit/test_build_food_tables.py` (conversions, CoFID values, vitamin A, portion rules and methods,
end-to-end build on a synthetic USDA download: missing nutrient → no row, changed raw file and shared alias stop the
build, label map), `tests/api/test_seed_database.py` (real tables load, catalog works, idempotent, fixtures refused),
`tests/api/test_extra_food_groups.py`.

**Dietitian questions (ΠΡΟΣΧΕΔΙΟ).** Olive oil in `fats_oils` (KIDMED 2.0 scores olive oil as positive); the 0.5×/1.5×
convention; poultry and casserole portions from Australia/New Zealand rows; chocolate milk in dairy; spaghetti
bolognese and the other mince dishes in meat; dolmades in refined_grains; taramasalata in fats_oils; US
fortification of USDA milk (vitamins A, D).

### §2 addendum: portion method labels and fixes (2026-12-04, second commit)

- **`multiplier_convention`.** The small and large rows made by 0.5×/1.5× now have their own method
  `multiplier_convention` (the medium row keeps `group_default` or `usda_portion`). Added to the loader's closed list
  (`PORTION_METHODS`); the database column has no CHECK on method, so no migration. Decision
  `docs/decisions/2026-12-04_portion_conventions.txt`: both conventions (range → lower/midpoint/upper; single value →
  0.5×/1.5×) are ours, not from a source, to be replaced by IUNA P25/P50/P75. Foods: range 68; guide single value
  + multipliers 46; USDA household unit + multipliers 55; USDA small/medium/large 10.
- **Whole-milk Greek yogurt loggable.** New optional column `cup_weight_from` in `food_selection.csv`: WHO yogurt
  175 ml converted with the cup weight of plain whole-milk yogurt (fdc 171284, 245 g/cup), as for the other yogurts:
  90.6 / 181.2 / 271.8 g. Probably underestimated (strained yogurt is denser): dietitian check.
- **Still not loggable (9):** CoFID dishes tzatziki, houmous, falafel, taramasalata, baklava, dolmades, πίτα με
  καλαμάκι, πίτα γύρος (CoFID has no portions); olives (USDA gives the weight of one olive only, 2.7 g).
- **Dietitian question added:** chocolate milk counted as dairy (an encouraged group, so it counts for the variety
  card) although it has added sugar.
- **Hellenic Health Foundation tables (checked, nothing changed):** `https://www.hhf-greece.gr/tables` returns 404;
  `hhfgreece.gr` does not resolve. The HHF home page says the foundation closed in 2023 and its work continues at the
  Academy of Athens (ΚΕΕΔΥ, academyhealth.gr); it offers no food tables or download.

## §3 Repository cleanup (done 2026-12-06)

**Demo code paths removed.** `DEMO_MODE` (setting, guards, startup warning, `demo_mode` in `/admin/system-status`),
the `demo` values of `PHOTO_CONTENT_FILTER` / `PHOTO_RECOGNIZER` (allowed: `none | real`, `none | olivegemma`; an old
`demo` value now fails validation), `DemoNsfwFilter`, `DemoFaceGate`, `DemoBrightnessFilter`, `DemoRecognizer`,
`is_demo`, `has_demo`, pipeline `kind` (the photo audit's `pipeline` is now always `"real"`, as for text),
`photo_pipeline: demo` in the status, `scripts/seed_demo.py`, `scripts/demo_backend.sh`, `make demo`,
`tests/api/test_demo_seed.py`. Swagger description rewritten (local test with PostgreSQL, `make seed`,
`create_participant.py`). Tests that need a photo pipeline use `backend/tests/fakes.py` (`build_app(fake_photo=True)`);
nothing under `app/` can import them. The five `scripts/demo_*.py` (synthetic rule-engine / presenter checks) are
not demo code paths and stay.

**Stubs.** Deleted the 18 marked "delete" in §0.2 (`ai_pipeline/{config,pipeline}.py`,
`text/krikri_text_extractor.py`, `vision/olivegemma_client.py`, `api/{game,webhooks}.py`, `schemas/{ask,game}.py`,
`services/{game,notification}_service.py`, `jobs/scheduler.py`, `scripts/{train_food_gate,load_efsa_data,
load_usda_foods,generate_synthetic_users,ingest_efsa_pdfs}.py`, `tests/conftest.py`, `tests/e2e/`, four
`tests/integration/test_*` stubs). Kept with a one-line "Not implemented … tracked in …" docstring:
`scripts/export_pilot_data.py`, `app/jobs/safety_monitoring.py`, `ai_pipeline/rag/rag_qa.py`, `app/api/ask.py` (501).

**Stray files deleted.** `eval.txt`, `eval_review_current.csv`, `eval_review_filtered.csv` (source excerpts),
`inspect_filters.txt`, `inspect.tsx`, 7 placeholder notebooks, `frontend/pnpm-lock.yaml`,
`frontend/pnpm-workspace.yaml` (checked: Vite dev server still serves `face_gate_params.json` from `backend/`, 200),
`scripts/convert_food_gate_tfjs.sh` and the `food-gate` extra (tensorflow), `ml_data/` and its `.gitignore` rules,
`backend/models/` (README + `.gitkeep`), empty `data/greek_foods.csv` and `data/usda_foods.csv`, Unity folders
(`game/unity_project/`, `game/webgl_build/`), their `.gitignore` rules, the Nginx `/game/` location and its two volume
mounts. `game/README.md` says the game will be a JavaScript framework later. Not deleted (not in §0.3):
`data/cdc_bmi_lms.csv`, `data/nasem_eer_2023.csv` (read by nothing; listed in §0.4 for a later decision).

**`make models`** (`scripts/download_models.py`): SigLIP and Falconsai from Hugging Face at the pinned revisions,
YuNet from `opencv/opencv_zoo` at the pinned commit (Git LFS URL), OliveGemma at the documented revision (no sha256 pin;
checked if `OLIVEGEMMA_SHA256` is set). Pins are read from `app/config.py` / `face_gate_params.json`, never typed again.
Each download goes to a temporary directory under `models/`, is checked (sha256, `REVISION.txt` written and re-read)
and only then replaces the target. `FOOD_GATE_FROM=<dir>` copies the private food gate ONNX files and metadata
(pinned metadata sha256, equal to `docs/results/food_gate_v2/`, each ONNX sha256 from the metadata). `--check`
verifies without downloading. Verified: `--check` on the local `models/` (all 5 ok); real download of YuNet and
Falconsai and the food gate copy into a scratch directory (same files and sha256). Tests:
`tests/unit/test_download_models.py` (no network).

**`make rag`** → `scripts/ingest_rag_sources.py --build $(RAG_FLAGS)` (approved sources only by default).

**Docker.** One way: `./models` is mounted read-only at `/models` in the backend (dev and prod) and llm services; the
code is in `/app`, so the defaults (`ROOT / "models"`, `ROOT = /`) point there and no `*_DIR` variable is needed. The
Krikri `.gguf` moves to `models/`. `.env.example`: removed `DEMO_MODE`, the relative `OLIVEGEMMA_DIR` (it would have
resolved to `/app/models` in the container) and three unused variables (`MODELS_DIR`, `KRIKRI_MODEL_PATH`,
`EMBEDDING_MODEL_PATH`). `make build-frontend` runs `scripts/sync_models.sh` first (run: OK).

**Docs.** `README.md`, `backend/README.md`, `docs/api.md` (no `DEMO_MODE` section; system-status fields),
`docs/project_structure_ai.md` §1, §2, §8, §9 (and the stale lines in §4, §6, §7, §10), `docs/deployment.md`,
`backend/rag_db/README.md`, `game/README.md`, `.env.example`. Historical documents (`docs/backend_spec_v1.md`,
`docs/2026-11-15_frontend_report.md`, `docs/card_catalog_proposal.md`, `docs/decisions/`) are left as written.

**Verified (2026-12-06).** Backend `pytest -m "not model"`: 975 passed, 11 skipped. Frontend: 90 passed, build OK.

## §4 End-to-end smoke test (done 2026-12-06)

Run on this laptop: `make db-up && make migrate && make seed` (seed: "already up to date"), then the backend on the host
with `ENVIRONMENT=development`, `DATABASE_URL` = the dev PostgreSQL, throw-away secrets (not written to the repo),
`PHOTO_CONTENT_FILTER=real` (NSFW, face gate and food gate loaded from `models/` in 15 s) and `PHOTO_RECOGNIZER=none`
(OliveGemma on CPU takes ~26 min per photo; the photo path returns 503 until the AUTh GPU).
`python scripts/create_participant.py --sex F --age-years 12 --arm intervention` worked against PostgreSQL and printed a
key (pseudonym `93eba663-…`, a test participant in the dev database only).

`scripts/smoke_test.sh` (`make smoke`; curl + python3 standard library for JSON) runs health → login → `/me` →
`/food-groups` → `/foods/search?q=ψωμί` → `/meals/text` («φακές με ψωμί και φέτα») → `/meals/photo` (expects 503
here; `SMOKE_PHOTO_STATUS`) → `/meals/confirm` (and the same body again: idempotent) → `/days` → `/feedback/today` →
`/admin/system-status` without token (401) and with it, and exits non-zero on any unexpected status or content
(checked: wrong admin token → exit 1, wrong key → exit 1). It never prints the key or tokens. Output:

```
smoke test against http://127.0.0.1:8000/api/v1 (today 2026-12-06)
ok   GET    /health                                      200
     foods loggable: 179
ok   POST   /auth/login                                  200
ok   GET    /me                                          200
ok   GET    /food-groups                                 200
     groups: 16 (9 shown)
ok   GET    /foods/search?q=%CF%88%CF%89%CE%BC%CE%AF     200
     ψωμί: bread_white, bread_multigrain, bread_village, bread_wholewheat
ok   POST   /meals/text                                  200
     suggestions: lentils, bread_white, feta
ok   POST   /meals/photo                                 503 {"photo_unavailable":true}
ok   POST   /meals/confirm                               201
     food groups: legumes, dairy
ok   POST   /meals/confirm                               200
ok   GET    /days?from=2026-12-06&to=2026-12-06          200
ok   GET    /feedback/today                              200
     messages: 0 (needs 3 complete days), groups today: legumes, dairy
ok   GET    /admin/system-status                         401
ok   GET    /admin/system-status                         200
     foods: {'rows': 188, 'loggable': 179, 'excluded': 9}
     dataset_versions: food_aliases=390, food_nutrients=1991, food_portions=537, food_sources=3, foods=188, nutrients=11, olivegemma_label_map=337
     photo: unavailable {'nsfw': 'real', 'face': 'real', 'food_gate': 'real', 'recognizer': 'missing'}
SMOKE TEST PASSED
```

Notes: «φέτα» and «φακές» resolve to `feta` and `lentils`, «ψωμί» to `bread_white`; the confirm response lists
`legumes, dairy` only because `refined_grains` is a hidden group (decision 2026-12-04). No messages on day one: the rule
engine needs 3 complete days. The backend log had no ERROR or traceback.

## §5 Follow-ups (2026-12-06)

1. **Fortification** (decision `docs/decisions/2026-12-06_fortification.txt`; report section "Nutrient rows dropped for
   fortification" and "Fortification check"). Milks → USDA items without added vitamins A and D (172217, 172205);
   cornflakes → CoFID unfortified (11-745); cookies → USDA unenriched (172820, 172819); chocolate milk (every USDA
   chocolate milk is fortified): vitamin A and D rows dropped; bran flakes and chocolate rice cereal (CoFID has only
   fortified ones): vitamin A, D, iron, folate and B12 rows dropped. New column `drop_nutrients` in `food_selection.csv`;
   the build stops on a fortified description without it. `make food-tables` and `make seed` re-run (1977 nutrient
   rows). Limit: enriched flour that the description does not mention cannot be detected (dietitian question).
2. **Smoke test isolation.** `scripts/smoke_test.sh` creates `pyramid_smoke_<timestamp>_<pid>` on the dev server,
   migrates, seeds, starts its own backend (port 8765, throw-away secrets) and participant, runs the path, and drops the
   database at exit (also on failure: checked with a forced failure, exit 1, database dropped). Negative checks (wrong
   key, no / wrong admin token → 401) are read-only; the run ends by checking that exactly one meal exists. Then the dev
   database was reset (`make db-reset`, migrate, seed): 0 participants, 0 meals, 0 audit rows, 188 foods.
3. **`data/cdc_bmi_lms.csv`, `data/nasem_eer_2023.csv` deleted** (nothing read them; `assessment.py` only mentions EER
   as a concept). `THIRD_PARTY_LICENSES.md` reference-data table now lists USDA FDC, CoFID (OGL v3.0 attribution) and
   the Prolepsis guide instead of NASEM, CDC and the empty HHF/USDA files.
4. **OliveGemma categories.** `JamesZar/OliveGemma-3B` at `254d03a…` contains `.gitattributes`, `OliveGemma_Logo.png`,
   `README.md`, `Workflow.JPG`, `config.json`, `generation_config.json`, `model.safetensors`, `processor_config.json`,
   `tokenizer.json`, `tokenizer_config.json`; the local README and config are byte-identical. No labels or categories
   file, no `id2label`; the model card says the canonical class vocabulary was given to the compared models but does not
   publish it. Nothing changed.
5. **Prompt file** moved to `docs/ai_prompts/2026-12-04_cleanup.md`.
6. **Ruff** pinned in `[dev]` (`ruff==0.17.6`, was `>=0.7` and not installed). `ruff check backend scripts`: fixed the
   only real errors (5 unused imports, 1 redefinition: `app/api/meals.py`, `tests/api/conftest.py`,
   `tests/api/test_config.py`, `tests/api/test_photo_text.py`); no undefined names. Not changed (style, ~5,400):
   E501 line length (2,253; the code uses 120 columns, the config says 100), RUF001-003 Greek letters in strings,
   comments and docstrings (2,708; intended), UP045/UP007/UP035 typing style, I001 import order, E741, B905, B008,
   E731, RUF012/RUF059 and one B017 (`tests/unit/test_models.py:61`, `pytest.raises(Exception)`).
7. **980 → 975.** Collected test IDs at 7ceecc6 and 7410107 compared. Removed: demo-only tests in `test_config.py`
   (DEMO_MODE default/warning, refusal outside development, development allows demo), `test_demo_seed.py` (3),
   `test_photo_components.py` (demo defaults, demo components refused/allowed, mixed/demo pipeline kinds). **Not
   demo-only and removed by mistake** (the rewrite of `test_config.py` cut off the end of the file):
   `test_candidate_thresholds_are_settings`, `test_empty_control_access_from_means_never_and_bad_timezone_rejected`,
   `test_secrets_hidden_in_repr`. Restored unchanged. The `test_production_refuses_to_start[...]` IDs only changed
   index after the DEMO_MODE case was removed. Backend now: 986 passed, 11 skipped.


## §6 Ciqual as the primary nutrient source (2026-12-06)

Ciqual 2025 (ANSES; doi:10.57745/RDMHWY; Licence Ouverte / Etalab 2.0, verified; MD5 and sha256 checked, recorded in
`data/sources.csv`) replaces USDA as primary source: 182 Ciqual, 5 CoFID (3 composite dishes, 2 exceptions), 7 USDA
(reasons in the report and the decision `docs/decisions/2026-12-06_ciqual_primary.txt`). Nutrients by name; vitamin A
= retinol + beta-carotene/6; folate DFE where given, else total folate; "-" / "< x" -> no row, "traces" -> 0, comma
decimals. Portions unchanged (new column `portion_usda_id`; `food_portions.csv` identical for the 188 existing foods).
Six missing dishes found in Ciqual and added (lentil soup, stuffed tomatoes, keftedes, toast, tiropita, briam);
`missing_dishes.csv` now 18. The enriched-flour work of the same day was discarded (see the fortification decision
addendum); its build guard stays for USDA fallbacks. Left-censored values (researcher's decision, Decision 5):
Ciqual "< x" -> x/2 for every nutrient (EFSA 2010 middle bound), marked in `food_nutrients.csv` column `value_note`;
foods with no value: sodium 6 (was 31), iron 8 (was 20), calcium 9 (was 14).
