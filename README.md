# PYRAMID

**P**rivacy-preserving **Y**outh-oriented **R**eward-based **AI** **M**onitoring of **I**ntake and **D**iet

An AI-assisted, gamified dietary logging web application for children and adolescents (10–16) attending sports academies. Developed as part of an MSc thesis (University of Macedonia, in collaboration with the Aristotle University of Thessaloniki) and evaluated in a 12-week pilot randomised controlled trial.

> ⚠️ Research prototype under active development. Educational and research use only. It does not provide medical diagnosis, therapeutic diets or weight-loss advice.

## What it does

- **Meal logging** by photo, search or free Greek text. The child always confirms or corrects the suggestions; only
  confirmed meals are stored.
- **Photo screening and dish recognition.** The browser rejects photos with a face or without food before anything
  is sent. Photos that pass are sent to the university server, screened again (NSFW, faces, food/non-food), recognised by
  OliveGemma-3B **in memory only**, and discarded. No photo is ever written to disk. There is no portion estimation:
  the child picks the portion.
- **Nutrition engine.** Deterministic matching against a food-composition table and EFSA reference values, with no AI
  involved.
- **Friendly feedback.** Fixed, pre-approved messages; optionally reworded by Llama-Krikri-8B in the background and
  checked by a safety validator before display.
- **Educational AI chat** (planned). Retrieval over expert-approved sources exists; answering (`POST /ask`) does not
  yet.
- **Cards** from one pack a day (drawn nightly by the backend: more logged meals and food groups, better odds) that feed Fridge Fight, a card game against
  the computer. No leaderboards.
- **Safety layer.** Validated output, no calories/BMI/weight talk, an open safety alert silences all intake feedback,
  alerts handled by an on-call researcher.

## Design principles

- **The AI explains; it is never the source of truth.** Databases hold the facts, code does the maths, and validation has the final say.
- **On-premise only.** All processing runs on university infrastructure, with no third-party services.
- **Pseudonymised.** Servers know participants only by code.
- **Non-stigmatising.** Children receive food-group feedback, never calories, nutrient targets or BMI.

## Stack (subject to change)

Vue 3 PWA + ONNX Runtime Web · FastAPI · PostgreSQL · ONNX Runtime / PyTorch (vision models) ·
Llama-Krikri-8B-Instruct via an OpenAI-compatible local server (Ollama / llama.cpp) · ChromaDB (RAG) · Nginx

## Status

🚧 Pre-alpha, not yet piloted. Detailed, file-level status (what is complete or not implemented) lives in
[`docs/project_structure_ai.md`](docs/project_structure_ai.md) (Greek). In short, as of 6 December 2026:

| Area | State |
|---|---|
| Backend API, audit, rule engine, text → food matching, frontend logging flows | Working; tested |
| Photo filters (browser food gate; server NSFW, face gate, food gate) and OliveGemma | Working; open measurements and expert decisions |
| Food-composition tables | 303 foods (every one of the 216 OliveGemma classes leads to one), mainly from the French Ciqual 2025 table (plus CoFID 2021 and USDA FDC where Ciqual lacks a food), in PostgreSQL (`make seed`); portions from the Greek national dietary guide and USDA household measures (draft, dietitian review) |
| Krikri rewording | Implemented (background, validated); not yet evaluated with the real model |
| Card game (Fridge Fight, `docs/game/README.md`) | Working; tested in the browser, not yet on phones; copy awaits approval |
| Educational chat / RAG answers, automatic risk detection | Not implemented |
| Deployment on university infrastructure, DPIA / GDPR documents | Outline; open items listed in `docs/dpia.md` |

Decisions and their rationale: `docs/decisions/`.

## Repository layout

```
├── docs/            Architecture, API, deployment, GDPR/DPIA, ephemeral processing, content safety
├── data/            Reference data, version-controlled (EFSA, food tables built from Ciqual/CoFID/USDA, sources.csv)
├── backend/         FastAPI app, deterministic rule_engine, ai_pipeline, tests
├── frontend/        Vue 3 PWA, incl. the in-browser filters (src/ml/)
├── game/            Card game: README only, the code is in frontend/src/game/
├── nginx/           Reverse proxy; enforces the 1 MB photo limit
├── scripts/         Food tables, seed, model download, RAG ingestion, smoke test, Rule 7 verification
├── models/          Model weights (gitignored; `make models`)
├── notebooks/       Research notebooks (Krikri on Kaggle)
├── pilot_study/     Protocol, ethics, consent, questionnaires, results
├── thesis/          LaTeX thesis
└── paper/           Journal manuscript
```

Several directories are deliberately absent from version control and are produced
on the machine that runs the system: `models/` (weights, `make models`), `backend/rag_db/`
(vector store, `make rag`) and `data/raw/` (food-composition downloads, only needed to
rebuild the food tables with `make food-tables`).

## Setup

Requirements: Docker with the NVIDIA container toolkit, a GPU, Node 22 for
frontend work, and **swap disabled on the host** — the last one is a
precondition for the ephemeral-photo guarantee.

```bash
cp .env.example .env          # fill in every secret
make models FOOD_GATE_FROM=<dir with the private food gate files>   # public models at their pins + food gate
make db-up && make migrate && make seed                              # PostgreSQL (dev container) + real food tables
python scripts/create_participant.py --sex F --age-years 12 --arm intervention   # prints an access key once
```

Backend on the host: see `backend/README.md`. Frontend dev server: `make frontend` (proxies `/api` to the
backend). `make smoke` runs the end-to-end check in a temporary database that it creates and drops (needs `make db-up`). Docker stack: `make up`
(the backend reads `./models` mounted at `/models`).

```bash
make test                     # backend suite
make check-ephemeral          # must pass before any participant is enrolled
make deploy                   # production stack (docker-compose.prod.yml)
```

`make help` lists every target.

## Licence

Our code is MIT (`LICENSE`). The models, datasets and libraries we build on
carry their own terms — see `THIRD_PARTY_LICENSES.md`, which also lists the
obligations we have to honour.
