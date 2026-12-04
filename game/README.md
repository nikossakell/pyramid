# Card game (Unity, WebGL)

> **Status (4 December 2026): not started.** `unity_project/` and `webgl_build/` contain only `.gitkeep`. The
> backend side of the cards exists; the game itself, its API and the frontend screen do not.

## What exists

| Part | State |
|---|---|
| Card rules (`backend/rule_engine/card_rules.py`) | ✅ Cards for regular logging, never for eating less; at most 3 a day |
| Nightly drop (`backend/app/jobs/daily_card_drops.py`) | ✅ Idempotent; recorded in `job_runs` |
| `GET /cards`, `POST /cards/{id}/open` | ✅ |
| Card catalogue (content of each card) | Proposal only: `docs/card_catalog_proposal.md` |
| Frontend "Cards" tab (S14) | ⬜ `PlaceholderView.vue` |
| `/game/*` API, `app/api/webhooks.py`, `services/game_service.py`, `schemas/game.py` | ⬜ stubs |
| Unity project and WebGL build | ⬜ empty |
| Nginx `location /game/` | Configured (serves `webgl_build` when it exists) |

## Planned layout

```
game/
├── unity_project/     # Unity editor project (source)
└── webgl_build/       # compiled WebGL output, served by Nginx at /game/
```

The compiled build (`webgl_build/Build/game.data`, `game.framework.js`,
`game.wasm`) is a build artefact and should stay gitignored.

## Building (when the project exists)

1. Open `unity_project/` in the Unity editor.
2. Build target: WebGL, compression disabled (Nginx handles gzip).
3. Output directory: `../webgl_build`.

## Planned integration

The game is meant to run in an iframe inside the PWA and exchange `postMessage`
events with it; the backend side would be `backend/app/api/webhooks.py`. None of
this is implemented yet. Battles are against the CPU only. There are no
leaderboards and no child-to-child comparison, by design.
