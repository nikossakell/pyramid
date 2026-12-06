"""GET /health — χωρίς JWT. Ελέγχει ότι η βάση απαντά· δεν δίνει εκδόσεις ή ρυθμίσεις.

`foods`: how many foods the app can log (from the food tables, migration 005), or "empty" when there are none
(then text, search and photo return 503 foods_unavailable; run `make seed`). Not personal data.
"""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.dependencies import DbDep

router = APIRouter(tags=["health"])


@router.get("/health", summary="Η εφαρμογή και η βάση απαντούν")
def health(request: Request, db: DbDep):
    try:
        db.execute(text("SELECT 1"))
        catalog = request.app.state.catalog_store.peek()
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ok", "foods": len(catalog.foods) if catalog is not None else "empty"}
