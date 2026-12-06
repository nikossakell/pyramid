# System architecture

> Status: outline. Fill in alongside `docs/diagrams/system_architecture.png`. Current, file-level description (Greek):
> `docs/project_structure_ai.md`.

## 1. Overview

## 2. Components

| Component | Responsibility |
|---|---|
| Frontend (Vue 3 PWA) | Capture, in-browser face gate and food gate, image preparation, confirmation UI |
| Nginx | TLS termination, 1 MB cap on `/api/meals/photo`, static and game hosting |
| Backend (FastAPI) | API, content safety (NSFW → face gate → food gate #2), orchestration, persistence |
| Rule engine | Deterministic assessment, evaluation and rules -- the source of truth |
| AI pipeline | Filters (Falconsai NSFW, YuNet, EfficientNet-B0 + SigLIP), OliveGemma (vision), Krikri presenter + safety validator (text), e5 + ChromaDB (RAG retrieval; answering not implemented) |
| LLM service | Local OpenAI-compatible server for Krikri 8B Q4_K_M: llama.cpp (Docker) or Ollama (development). Optional |
| PostgreSQL | Pseudonymised participant, meal, recommendation, game and audit data |

## 3. The photo path

See `docs/diagrams/photo_pipeline.png` and `docs/ephemeral-processing.md`.

## 4. Where the numbers come from

The rule engine computes every number. The LLM only rewords, and
`ai_pipeline/presentation/safety_validator.py` rejects any output whose numbers
differ from the engine's.

## 5. Data sources

Food composition (since 6 December 2026): the French Ciqual 2025 table (ANSES) as primary source;
McCance and Widdowson's CoFID 2021 for composite dishes Ciqual lacks; USDA FoodData Central SR Legacy
only for foods neither has (and for household portion weights). `data/food_selection.csv`
(hand-curated, 194 foods) says which source item stands for each food; `scripts/build_food_tables.py`
writes `data/foods.csv`, `food_nutrients.csv`, `food_portions.csv`, `food_aliases.csv` (sources,
licences and sha256 in `data/sources.csv`; report in `docs/food_tables_report.md`) and `make seed`
loads them into PostgreSQL. Portions come from USDA household measures or from the reference
portions of the Greek national dietary guide (Prolepsis 2014, Tables 22–25). Greek dishes with no
source are listed in `data/missing_dishes.csv`. There are no demo foods.
