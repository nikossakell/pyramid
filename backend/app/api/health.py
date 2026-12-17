"""GET /health — χωρίς JWT. Ελέγχει ότι η βάση απαντά· δεν δίνει εκδόσεις ή ρυθμίσεις.

`foods`: how many foods the app can log (from the food tables, migration 005), or "empty" when there are none
(then text, search and photo return 503 foods_unavailable; run `make seed`). Not personal data.

GET /clock — χωρίς JWT. Το ρολόι της εφαρμογής: ζώνη (APP_TIMEZONE), τώρα (UTC) και «σήμερα» στη ζώνη. Το PWA ορίζει
την «ημέρα» με αυτά (lib/dates.ts), όχι με τη ζώνη ή την ώρα της συσκευής, ώστε frontend, backend και βάση να
συμφωνούν (Απόφαση 2026-12-17).
"""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.clock import local_today
from app.dependencies import DbDep, NowDep, SettingsDep

router = APIRouter(tags=["health"])


@router.get("/health", summary="Η εφαρμογή και η βάση απαντούν")
def health(request: Request, db: DbDep):
    try:
        db.execute(text("SELECT 1"))
        catalog = request.app.state.catalog_store.peek()
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ok", "foods": len(catalog.foods) if catalog is not None else "empty"}


@router.get("/clock", summary="Ρολόι της εφαρμογής: ζώνη, τώρα (UTC) και «σήμερα» (για την «ημέρα» του PWA)")
def clock(settings: SettingsDep, now: NowDep):
    return {"timezone": settings.APP_TIMEZONE, "now": now.isoformat(), "today": local_today(settings.tz, now).isoformat()}
