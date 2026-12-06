# Card game

> **Status (6 December 2026): not started.** The game will be written later with a **JavaScript framework**, as part
> of the PWA (not Unity). The Unity placeholders (`unity_project/`, `webgl_build/`, the Nginx `/game/` location and the
> `game` / `webhooks` API stubs) were removed on 4 December 2026 (`docs/cleanup_2026-12.md` §3).

## What exists

| Part | State |
|---|---|
| Card rules (`backend/rule_engine/card_rules.py`) | ✅ Cards for regular logging, never for eating less; at most 3 a day |
| Nightly drop (`backend/app/jobs/daily_card_drops.py`) | ✅ Idempotent; recorded in `job_runs` |
| `GET /cards`, `POST /cards/{id}/open` | ✅ |
| Card catalogue (content of each card) | Proposal only: `docs/card_catalog_proposal.md` |
| Frontend "Cards" tab (S14) | ⬜ `PlaceholderView.vue` |
| Game screens and any game API | ⬜ not designed |

## Design constraints (unchanged)

Battles are against the computer only. There are no leaderboards and no child-to-child comparison, by design.
