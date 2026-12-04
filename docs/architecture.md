# System architecture

> Status: outline. Fill in alongside `docs/diagrams/system_architecture.png`. Current, file-level description (Greek):
> `docs/project_structure_ai.md`.

## 1. Overview

## 2. Components

| Component | Responsibility |
|---|---|
| Frontend (Vue 3 PWA) | Capture, in-browser food gate (face gate pending approval), image preparation, confirmation UI |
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

Primary food composition: Hellenic Health Foundation (`data/greek_foods.csv`).
USDA FoodData Central (`data/usda_foods.csv`) is a fallback for foods missing
from the Greek table only. **Both are still empty (4 December 2026)**: the
application runs on 24 demo foods (`data/demo_foods.csv`) and refuses to start
in production with them.
