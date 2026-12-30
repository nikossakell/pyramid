"""
POST /ask — Βοηθός: εκπαιδευτικές ερωτήσεις από τη βάση γνώσης (RAG, Βήμα 5.2). Βλ. app/services/ask_service.py και
ai_pipeline/rag/rag_qa.py. Με ASK_ENABLED=false (προεπιλογή): 501 {"not_implemented": "5.2"} όπως πριν.

Απαντήσεις: 200 AskOut (και για F3/F5/F6/support: το παιδί παίρνει πάντα κείμενο) · 422 κενή / πολύ μεγάλη ερώτηση ·
429 {"detail": "ask_limit"} μετά από ASK_MAX_PER_DAY ερωτήσεις σήμερα · 503 {"ask_unavailable": true} (δεν φόρτωσε) ·
503 {"ask_busy": true} (απαντά ήδη σε άλλη ερώτηση).
"""
import logging
from typing import Optional

from fastapi import APIRouter, Body, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from ai_pipeline.rag.rag_qa import CLARIFY_SUGGESTIONS, SUGGESTIONS
from app.core.clock import local_today
from app.dependencies import CurrentParticipant, DbDep, NowDep, SettingsDep
from app.schemas.ask import AskOut, AskRequest
from app.services import help_messages, risk_alerts
from app.services.ask_service import AskBusy, AskUnavailable
from app.services.feedback_service import age_years

router = APIRouter(tags=["ask"])
log = logging.getLogger("pyramid.ask")
NOT_IMPLEMENTED = {"not_implemented": "5.2"}
ASK_UNAVAILABLE = {"ask_unavailable": True}
ASK_BUSY = {"ask_busy": True}


@router.post("/ask", response_model=AskOut, response_model_exclude_none=True,
             summary="Ερώτηση στον Βοηθό (βάση γνώσης + Krikri· 501 με ASK_ENABLED=false)",
             responses={501: {"description": "Ο Βοηθός είναι απενεργοποιημένος (ASK_ENABLED=false)",
                              "content": {"application/json": {"example": NOT_IMPLEMENTED}}},
                        429: {"description": "Όριο ερωτήσεων για σήμερα", "content": {"application/json": {
                            "example": {"detail": "ask_limit"}}}},
                        503: {"description": "Ο Βοηθός δεν φόρτωσε ή απαντά ήδη σε άλλη ερώτηση",
                              "content": {"application/json": {"examples": {
                                  "unavailable": {"value": ASK_UNAVAILABLE}, "busy": {"value": ASK_BUSY}}}}}})
async def ask(request: Request, participant: CurrentParticipant, db: DbDep, settings: SettingsDep, now: NowDep,
              body: Optional[AskRequest] = Body(None)):
    if not settings.ASK_ENABLED:
        return JSONResponse(NOT_IMPLEMENTED, status_code=501)
    if body is None:
        return JSONResponse({"detail": "question_required"}, status_code=422)
    service = request.app.state.ask_service
    if await run_in_threadpool(service.asked_today, db, participant, now) >= settings.ASK_MAX_PER_DAY:
        return JSONResponse({"detail": "ask_limit"}, status_code=429)
    # Έλεγχος κινδύνου για alerts (RISK_AUTO_ALERTS_ENABLED), πριν από το μοντέλο και ανεξάρτητα από αυτό: ένα σήμα
    # δεν χάνεται αν ο Βοηθός δεν φόρτωσε. Δεν αλλάζει την απάντηση· το κείμενο δεν αποθηκεύεται.
    await run_in_threadpool(_risk_check, db, settings, participant.id, body.question, now)
    try:
        result = await run_in_threadpool(service.ask, body.question, age_years(participant, local_today(settings.tz, now)))
    except AskUnavailable as e:
        out = dict(ASK_UNAVAILABLE)
        if settings.diagnostics_enabled:
            out["diagnostics"] = {"stages": [{"stage": "load", "status": "error", "ms": 0.0, "detail": str(e)}]}
        return JSONResponse(out, status_code=503)
    except AskBusy:
        return JSONResponse(ASK_BUSY, status_code=503)
    await run_in_threadpool(service.record, db, participant, body.question, result)
    help_token = (help_messages.issue_token(settings, participant.id, result.risk_categories, now)
                  if result.kind == "support" else None)
    return AskOut(kind=result.kind, text=result.text, parts=result.parts, sources=result.sources, helplines=result.helplines,
                  help_token=help_token,
                  suggestions=(list(CLARIFY_SUGGESTIONS) if result.kind in ("clarify", "about")
                               else list(SUGGESTIONS) if result.kind in ("no_info", "error") else []),
                  diagnostics={"stages": result.stages} if settings.diagnostics_enabled else None)


def _risk_check(db, settings, participant_id, question: str, now) -> None:
    try:
        risk_alerts.check_text(db, settings, participant_id, question, "ask", now)
        db.commit()
    except Exception as e:                  # το παιδί παίρνει πάντα απάντηση: ο Βοηθός ξανακάνει τον έλεγχο και κλείνει
        db.rollback()                       # με ασφαλές κείμενο αν αποτύχει κι εκεί. Στο log μόνο ο τύπος του σφάλματος.
        log.error("ask_risk_check_failed", extra={"fields": {"error": type(e).__name__}})
