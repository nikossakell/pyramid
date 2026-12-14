"""
/meals — φωτογραφία και κείμενο (προτάσεις, ΔΕΝ αποθηκεύονται), επιβεβαίωση (/meals/confirm), λίστα, διαγραφή
γεύματος ή τροφίμου (μόνο σήμερα, Απόφαση 2026-12-10). Καμία PATCH/PUT: η μερίδα δεν αλλάζει μετά το confirm.
Κάθε παιδί βλέπει και αγγίζει μόνο τα δικά του γεύματα· για ξένο γεύμα η απάντηση είναι 404, όχι 403.

/meals/photo (R4, Κανόνες 7-8): raw σώμα image/jpeg (ΟΧΙ multipart/UploadFile, που γράφει σε δίσκο πάνω από ~1 MB).
Το σώμα διαβάζεται σε κομμάτια στη RAM και η ανάγνωση σταματά μόλις ξεπεράσει το MAX_PHOTO_BYTES. Πριν διαβαστεί
οτιδήποτε: JWT (και ομάδα ελέγχου), διαθεσιμότητα (503) και αναστολή (403). Για ΚΑΘΕ λόγο απόρριψης η απάντηση είναι
η ίδια: 422 {"rejected": true}· ο λόγος γράφεται μόνο στο audit (photo_rejected, stored_bytes: 0). Για NSFW / face / food gate
το photo_rejected γράφει μόνο "content"· stage και σκορ πάνε στο screening_rejected, χωρίς κωδικό παιδιού.
"""
import logging
import time
import uuid
from datetime import date
from typing import Optional

from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from app.db.models import Meal
from app.dependencies import CatalogDep, CurrentParticipant, DbDep, NowDep, SettingsDep
from app.core.clock import local_today
from app.schemas.meal import (AlternativeOut, ConfirmMeal, ConfirmOut, DeleteItemOut, MealItemOut, MealOut, SuggestionOut,
                              SuggestionsOut, TextRequest)
from app.services import analysis_audit, meal_service, risk_alerts
from app.services.food_catalog import FoodCatalog
from app.services.photo_pipeline import PhotoRejected, RecognizerBusy, RecognizerUnavailable, elapsed_ms
from app.services.suggestion_service import (DeterministicTextExtractor, Suggestion, model_output_for_audit,
                                             photo_suspended, record_rejection, suggestions_from_photo,
                                             suggestions_from_segments, text_segments)

router = APIRouter(prefix="/meals", tags=["meals"])
photo_log = logging.getLogger("pyramid.photo")


def _client_trace(trace: list[dict]) -> list[dict]:
    """Το ίχνος για τον client (μόνο με DIAGNOSTICS): χωρίς σκορ (R1)."""
    return [{k: v for k, v in e.items() if k != "scores"} for e in trace]


def _log_stages(outcome: str, trace: list[dict], **extra) -> None:
    """Μία γραμμή ανά φωτογραφία, ΧΩΡΙΣ κωδικό παιδιού και χωρίς τίποτα από την εικόνα: στάδια, χρόνοι, σκορ."""
    level = logging.WARNING if any(e["status"] == "error" for e in trace) or outcome in ("unavailable", "error") \
        else logging.INFO
    photo_log.log(level, "photo_stages", extra={"fields": {"outcome": outcome, "stages": trace, **extra}})


def _photo_json(body: dict, status_code: int, settings, trace: list[dict], **diag) -> JSONResponse:
    if settings.diagnostics_enabled:
        body = {**body, "diagnostics": {"stages": _client_trace(trace), **diag}}
    return JSONResponse(body, status_code=status_code)


def meal_out(meal: Meal, catalog: FoodCatalog) -> MealOut:
    return MealOut(meal_id=meal.id, eaten_on=meal.eaten_on, meal_slot=meal.meal_slot, source=meal.source,
                   created_at=meal.created_at,
                   items=[MealItemOut(item_id=i.id, food_id=i.food_id, portion=i.portion, ai_suggested=i.ai_suggested,
                                      name_el=f.name_el if (f := catalog.get(i.food_id)) else i.food_id,
                                      food_group=f.food_group if f else None)
                          for i in meal.items])


def _http(e: meal_service.MealError) -> HTTPException:
    return HTTPException(e.status_code, e.detail)


def _suggestions(items: list[Suggestion], analysis_id: uuid.UUID, recognized: bool = True) -> SuggestionsOut:
    return SuggestionsOut(analysis_id=analysis_id, recognized=recognized, suggestions=[SuggestionOut(
        food_id=s.food_id, name_el=s.name_el, confidence_word=s.confidence_word,
        alternatives=[AlternativeOut(food_id=fid, name_el=name) for fid, name in s.alternatives],
        components=list(s.components) or None) for s in items])


REJECTED = {"rejected": True}                  # ΙΔΙΟ σώμα για κάθε λόγο απόρριψης (R4)
PHOTO_UNAVAILABLE = {"photo_unavailable": True}
PHOTO_BUSY = {"photo_busy": True}              # η ουρά του μοντέλου είναι γεμάτη· δοκίμασε ξανά (όχι απόρριψη)
PHOTO_OPENAPI = {
    "requestBody": {"required": True, "description": "Raw JPEG (όχι multipart), ≤ MAX_PHOTO_BYTES, μεγαλύτερη πλευρά ≤ "
                                                      "PHOTO_MAX_EDGE_PX. Στο Swagger: «Try it out» και επιλογή αρχείου.",
                    "content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}},
}
PHOTO_RESPONSES = {
    422: {"description": "Απόρριψη για ΟΠΟΙΟΝΔΗΠΟΤΕ λόγο (ίδιο σώμα· ο λόγος μόνο στο audit)",
          "content": {"application/json": {"example": REJECTED}}},
    403: {"description": "Αναστολή φωτογραφίας για τον κωδικό (κείμενο και αναζήτηση μένουν)",
          "content": {"application/json": {"example": PHOTO_UNAVAILABLE}}},
    503: {"description": "Η φωτογραφία δεν είναι διαθέσιμη (χωρίς μοντέλα, ή το μοντέλο δεν φόρτωσε) ή η ουρά του "
                         "μοντέλου είναι γεμάτη ({\"photo_busy\": true})· καμία από τις δύο δεν είναι απόρριψη",
          "content": {"application/json": {"examples": {"unavailable": {"value": PHOTO_UNAVAILABLE},
                                                        "busy": {"value": PHOTO_BUSY}}}}},
}


async def _read_limited(request: Request, limit: int) -> Optional[bytes]:
    """Το σώμα στη RAM, ή None μόλις ξεπεράσει το όριο (δεν διαβάζεται παραπέρα)."""
    declared = request.headers.get("content-length")
    if declared is not None and (not declared.isdigit() or int(declared) > limit):
        return None
    buf = bytearray()
    async for chunk in request.stream():
        buf += chunk
        if len(buf) > limit:
            return None
    return bytes(buf)


@router.post("/photo", response_model=SuggestionsOut, openapi_extra=PHOTO_OPENAPI, responses=PHOTO_RESPONSES,
             summary="Προτάσεις τροφίμων από φωτογραφία (τίποτα δεν αποθηκεύεται)")
async def photo(request: Request, participant: CurrentParticipant, db: DbDep, catalog: CatalogDep,
                settings: SettingsDep, now: NowDep):
    pipeline = request.app.state.photo_pipeline
    trace: list[dict] = []
    if not pipeline.available:
        reasons = pipeline.unavailable_reasons
        _log_stages("unavailable", trace, reasons=reasons)
        return _photo_json(PHOTO_UNAVAILABLE, 503, settings, trace, unavailable=reasons)
    if photo_suspended(participant, now):
        _log_stages("suspended", trace)
        return _photo_json(PHOTO_UNAVAILABLE, 403, settings, trace, unavailable=["suspended"])

    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    reason, raw, screening = None, None, None
    found, recognized = [], True
    if content_type != "image/jpeg":
        reason = "content_type"
    else:
        raw = await _read_limited(request, pipeline.max_bytes)
        if raw is None:
            reason = "too_large"
    if reason is None:
        def process():
            t0 = time.perf_counter()
            try:
                jpeg = pipeline.prepare(raw)
            except PhotoRejected as e:
                trace.append({"stage": "format", "status": "rejected", "ms": elapsed_ms(t0), "detail": e.reason})
                raise
            trace.append({"stage": "format", "status": "passed", "ms": elapsed_ms(t0)})
            pipeline.screen(jpeg, trace)
            return pipeline.recognize_traced(jpeg, trace)
        try:
            found, recognized = await run_in_threadpool(process)
        except PhotoRejected as e:
            reason, screening = e.reason, e.screening       # όχι το ίδιο το e: το traceback κρατά τα bytes
        except RecognizerUnavailable:                       # το μοντέλο δεν φόρτωσε: όπως «μη ρυθμισμένη», όχι απόρριψη
            _log_stages("unavailable", trace, reasons=["recognizer_unavailable"])
            return _photo_json(PHOTO_UNAVAILABLE, 503, settings, trace, unavailable=["recognizer_unavailable"])
        except RecognizerBusy:                              # ουρά γεμάτη: όχι απόρριψη, δεν μετρά στην αναστολή
            _log_stages("busy", trace)
            return _photo_json(PHOTO_BUSY, 503, settings, trace)
        except Exception as e:                              # fail-closed
            reason = "error"
            trace.append({"stage": "pipeline", "status": "error", "ms": 0.0, "detail": type(e).__name__})
        finally:
            raw = None                                      # καμία αναφορά στα bytes μετά την επεξεργασία
    else:
        trace.append({"stage": "format", "status": "rejected", "ms": 0.0, "detail": reason})
    if reason is not None:
        if screening is not None:
            analysis_audit.record_screening(db, screening, pipeline.versions, now)
            reason = "content"                              # με κωδικό παιδιού: ούτε stage ούτε σκορ
        await run_in_threadpool(record_rejection, db, participant, reason, settings, now)
        _log_stages("rejected", trace)
        return _photo_json(REJECTED, 422, settings, trace)

    items = suggestions_from_photo(catalog, found, settings.PHOTO_CONFIDENT_MIN)
    # Έξοδος του μοντέλου για την αξιολόγησή του, ΧΩΡΙΣ κωδικό παιδιού (app/services/analysis_audit.py): ετικέτες χωρίς
    # σκορ, food_id του resolver, ό,τι είδε το παιδί. Ποτέ bytes, διαστάσεις, EXIF ή hash της εικόνας.
    analysis_id = uuid.uuid4()
    model_labels, resolved_food_ids = model_output_for_audit(catalog, found)
    analysis_audit.record_analysis(db, "photo_processed", analysis_id, stored_bytes=0,
                                   model_id=pipeline.versions["recognizer"], model_labels=model_labels,
                                   resolved_food_ids=resolved_food_ids,
                                   pipeline="real",
                                   shown=analysis_audit.shown(items))
    await run_in_threadpool(db.commit)
    _log_stages("recognized" if recognized else "gates_only", trace, n_suggestions=len(items))
    out = _suggestions(items, analysis_id, recognized=recognized)
    if settings.diagnostics_enabled:
        out.diagnostics = {"stages": _client_trace(trace)}
    return out


@router.post("/text", response_model=SuggestionsOut, summary="Προτάσεις τροφίμων από ελεύθερο κείμενο (τίποτα δεν αποθηκεύεται)")
def text(body: TextRequest, request: Request, participant: CurrentParticipant, db: DbDep, catalog: CatalogDep,
         settings: SettingsDep, now: NowDep):
    extractor = DeterministicTextExtractor(catalog)
    segments = text_segments(extractor, body.text)
    items = suggestions_from_segments(catalog, segments)
    # ΧΩΡΙΣ κωδικό παιδιού και ΠΟΤΕ το κείμενό του: χωρίς model_labels (θα ήταν λέξεις του παιδιού), μόνο πλήθος τμημάτων
    # και food_id του πίνακα (null για τμήμα που δεν βρέθηκε), στη σειρά των τμημάτων.
    analysis_id = uuid.uuid4()
    resolved = [r.food_id if (r := catalog.resolver.resolve(seg)) is not None else None for seg in segments]
    analysis_audit.record_analysis(db, "text_processed", analysis_id, model_id=extractor.version,
                                   n_segments=len(segments), resolved_food_ids=resolved, pipeline="real",
                                   shown=analysis_audit.shown(items))
    # Ίδιος έλεγχος κινδύνου με τον Βοηθό (RISK_AUTO_ALERTS_ENABLED): μόνο κωδικός + κατηγορία στο alert, ποτέ το
    # κείμενο. Η απάντηση στο παιδί δεν αλλάζει (πρόταση για αλλαγή: docs/decisions/2026-12-13_admin_console.txt).
    risk_alerts.check_text(db, settings, participant.id, body.text, "meal_text", now)
    db.commit()
    return _suggestions(items, analysis_id)


# Σε κάθε φόρτωση του Swagger η ημερομηνία των παραδειγμάτων γίνεται «σήμερα» και το client_meal_id νέο UUID
# (app/api/docs.py). Δεύτερο «Execute» με το ίδιο σώμα: 200 και created=false (idempotency).
CONFIRM_EXAMPLES = {
    "lunch": {"summary": "Μεσημεριανό από πρόταση φωτογραφίας", "value": {
        "client_meal_id": "NEW_UUID", "eaten_on": "TODAY", "meal_slot": "lunch", "source": "camera",
        "items": [{"food_id": "lentils", "portion": "medium", "ai_suggested": True},
                  {"food_id": "wholegrain_bread", "portion": "small", "ai_suggested": True},
                  {"food_id": "feta", "portion": "small", "ai_suggested": False}]}},
    "breakfast": {"summary": "Πρωινό με χειροκίνητη καταχώριση", "value": {
        "client_meal_id": "NEW_UUID", "eaten_on": "TODAY", "meal_slot": "breakfast", "source": "manual",
        "items": [{"food_id": "milk", "portion": "medium", "ai_suggested": False},
                  {"food_id": "oats", "portion": "small", "ai_suggested": False},
                  {"food_id": "banana", "portion": "medium", "ai_suggested": False}]}},
}


CONFIRM_RESPONSES = {
    200: {"model": ConfirmOut, "description": "Το ίδιο client_meal_id με το ίδιο σώμα είχε ήδη αποθηκευτεί: "
                                              "επιστρέφεται το υπάρχον γεύμα (created=false), κανένα νέο"},
    409: {"description": "Το client_meal_id υπάρχει με ΑΛΛΟ σώμα (ή το γεύμα του διαγράφηκε)",
          "content": {"application/json": {"example": {"detail": "client_meal_id_conflict"}}}},
}


@router.post("/confirm", response_model=ConfirmOut, status_code=201, responses=CONFIRM_RESPONSES,
             summary="Αποθήκευση γεύματος που επιβεβαίωσε το παιδί (idempotent με client_meal_id· γραμμάρια μόνο στον server)")
def confirm(body: Annotated[ConfirmMeal, Body(openapi_examples=CONFIRM_EXAMPLES)], response: Response,
            participant: CurrentParticipant, db: DbDep, catalog: CatalogDep, settings: SettingsDep, now: NowDep):
    try:
        meal, created = meal_service.confirm_meal(
            db, catalog, participant, client_meal_id=body.client_meal_id, eaten_on=body.eaten_on,
            meal_slot=body.meal_slot.value, source=body.source.value,
            items=[i.model_dump(mode="json") for i in body.items], settings=settings, now=now)
    except meal_service.MealError as e:
        raise _http(e) from None
    if not created:
        response.status_code = 200
    elif body.analysis_id is not None:            # μόνο για νέο γεύμα: η επανάληψη δεν ξαναγράφει έκβαση
        analysis_audit.record_outcome(db, participant.id, body.analysis_id, meal,
                                      [i.model_dump(mode="json") for i in body.items])
        db.commit()
    groups = catalog.shown_groups(f.food_group for i in meal.items if (f := catalog.get(i.food_id)) is not None)
    return ConfirmOut(meal_id=meal.id, eaten_on=meal.eaten_on, meal_slot=meal.meal_slot, food_groups=groups,
                      created=created)


@router.get("", response_model=list[MealOut],
            summary="Τα γεύματά μου (προεπιλογή: σήμερα, έως 31 ημέρες)· όνομα, ομάδα, μερίδα ως λέξη, χωρίς γραμμάρια")
def list_meals(participant: CurrentParticipant, db: DbDep, catalog: CatalogDep, settings: SettingsDep, now: NowDep,
               from_: Optional[date] = Query(None, alias="from"), to: Optional[date] = Query(None)):
    today = local_today(settings.tz, now)
    try:
        meals = meal_service.list_meals(db, participant, from_ or to or today, to or from_ or today)
    except meal_service.MealError as e:
        raise _http(e) from None
    return [meal_out(m, catalog) for m in meals]


DELETE_RESPONSES = {
    404: {"description": "Δεν υπάρχει, είναι άλλου παιδιού ή έχει ήδη διαγραφεί",
          "content": {"application/json": {"example": {"detail": "not_found"}}}},
    409: {"description": "Το γεύμα δεν είναι της σημερινής ημέρας (eaten_on ≠ σήμερα, και για backdated γεύμα): "
                         "δεν αλλάζει πια",
          "content": {"application/json": {"example": {"detail": "meal_locked"}}}},
}


@router.delete("/{meal_id}", status_code=204, responses=DELETE_RESPONSES,
               summary="Διαγραφή γεύματος (soft delete, μόνο αν eaten_on == σήμερα)")
def delete(meal_id: uuid.UUID, participant: CurrentParticipant, db: DbDep, settings: SettingsDep, now: NowDep):
    try:
        meal_service.delete_meal(db, participant, meal_id, settings, now)
    except meal_service.MealError as e:
        raise _http(e) from None
    return Response(status_code=204)


@router.delete("/{meal_id}/items/{item_id}", response_model=DeleteItemOut, responses=DELETE_RESPONSES,
               summary="Διαγραφή ενός τροφίμου (soft delete, μόνο αν eaten_on == σήμερα· το τελευταίο διαγράφει το γεύμα)")
def delete_item(meal_id: uuid.UUID, item_id: uuid.UUID, participant: CurrentParticipant, db: DbDep,
                settings: SettingsDep, now: NowDep):
    try:
        meal_deleted = meal_service.delete_meal_item(db, participant, meal_id, item_id, settings, now)
    except meal_service.MealError as e:
        raise _http(e) from None
    return DeleteItemOut(meal_deleted=meal_deleted)
