# Card game: Fridge Fight

The game is part of the PWA. This folder holds only this pointer; there is no separate game build.

| Part | Where |
|---|---|
| Developer guide (how it works, add a card, foe or level, tune) | `docs/game/README.md` |
| Design and assets | `docs/game/PLAN.md`, `docs/game/ASSETS.md` |
| Decisions | `docs/decisions/2026-12-23_fridge_fight.txt` |
| Engine, renderer, data, art | `frontend/src/game/` |
| Screens (`/cards`, `/cards/levels`, `/cards/mine`, `/cards/play/:level`) | `frontend/src/views/game/`, `frontend/src/components/game/` |
| Card rules and nightly drop | `backend/rule_engine/card_rules.py`, `backend/app/jobs/daily_card_drops.py` |
| API | `GET /cards`, `POST /cards/{id}/open`, `GET /game/state` (`docs/api.md`) |

## Design constraints

Battles are against the computer only. There are no leaderboards and no child-to-child comparison. Ice comes only from
logging, never from winning. What happens in a battle stays on the device.
