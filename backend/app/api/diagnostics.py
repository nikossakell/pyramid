"""GET /diagnostics — βλ. app/services/diagnostics.py. 404 αν DIAGNOSTICS δεν είναι ενεργό (ποτέ σε production)."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.dependencies import CurrentParticipant, DbDep, OptionalCatalogDep, SettingsDep
from app.services.diagnostics import diagnostics

router = APIRouter(tags=["diagnostics"])


@router.get("/diagnostics", summary="Κατάσταση κάθε κομματιού της εφαρμογής (μόνο ανάπτυξη, DIAGNOSTICS=true)")
async def get_diagnostics(request: Request, participant: CurrentParticipant, db: DbDep, settings: SettingsDep,
                          catalog: OptionalCatalogDep):
    if not settings.diagnostics_enabled:
        raise HTTPException(404, "not_found")
    return await run_in_threadpool(diagnostics, db, settings, catalog, request.app.state.photo_pipeline,
                                   request.app.state.llm_probe, getattr(request.app.state, "ask_service", None))
