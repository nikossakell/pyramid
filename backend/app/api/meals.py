"""
/meals — φωτογραφία και κείμενο (προτάσεις, ΔΕΝ αποθηκεύονται), επιβεβαίωση (/meals/confirm), λίστα, διαγραφή.
Κάθε παιδί βλέπει και αγγίζει μόνο τα δικά του γεύματα· για ξένο γεύμα η απάντηση είναι 404, όχι 403.

/meals/photo (R4, Κανόνες 7-8): raw σώμα image/jpeg (ΟΧΙ multipart/UploadFile, που γράφει σε δίσκο πάνω από ~1 MB).
Το σώμα διαβάζεται σε κομμάτια στη RAM και η ανάγνωση σταματά μόλις ξεπεράσει το MAX_PHOTO_BYTES. Πριν διαβαστεί
οτιδήποτε: JWT (και ομάδα ελέγχου), διαθεσιμότητα (503) και αναστολή (403). Για ΚΑΘΕ λόγο απόρριψης η απάντηση είναι
η ίδια: 422 {"rejected": true}· ο λόγος γράφεται μόνο στο audit (photo_rejected, stored_bytes: 0). Για NSFW / face / food gate
το photo_rejected γράφει μόνο "content"· stage και σκορ πάνε στο screening_rejected, χωρίς κωδικό παιδιού.
"""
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
from app.schemas.meal import (AlternativeOut, ConfirmMeal, ConfirmOut, MealItemOut, MealOut, SuggestionOut,
                              SuggestionsOut, TextRequest)
from app.services import analysis_audit, meal_service
from app.services.food_catalog import FoodCatalog
from app.services.photo_pipeline import PhotoRejected, RecognizerBusy, RecognizerUnavailable
from app.services.suggestion_service import (DeterministicTextExtractor, Suggestion, model_output_for_audit,
                                             photo_suspended, record_rejection, suggestions_from_photo,
                                             suggestions_from_segments, text_segments)

router = APIRouter(prefix="/meals", tags=["meals"])


def meal_out(meal: Meal, catalog: FoodCatalog) -> MealOut:
    return MealOut(meal_id=meal.id, eaten_on=meal.eaten_on, meal_slot=meal.meal_slot, source=meal.source,
                   created_at=meal.created_at,
                   items=[MealItemOut(food_id=i.food_id, portion=i.portion, ai_suggested=i.ai_suggested,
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
    if not pipeline.available:
        return JSONResponse(PHOTO_UNAVAILABLE, status_code=503)
    if photo_suspended(participant, now):
        return JSONResponse(PHOTO_UNAVAILABLE, status_code=403)

    def reject(reason: str) -> JSONResponse:
        return JSONResponse(REJECTED, status_code=422)

    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    reason, raw, screening = None, None, None
    if content_type != "image/jpeg":
        reason = "content_type"
    else:
        raw = await _read_limited(request, pipeline.max_bytes)
        if raw is None:
            reason = "too_large"
    if reason is None:
        def process():
            jpeg = pipeline.prepare(raw)
            pipeline.screen(jpeg)
            return pipeline.recognize(jpeg)
        try:
            found = await run_in_threadpool(process)
        except PhotoRejected as e:
            reason, screening = e.reason, e.screening       # όχι το ίδιο το e: το traceback κρατά τα bytes
        except RecognizerUnavailable:                       # το μοντέλο δεν φόρτωσε: όπως «μη ρυθμισμένη», όχι απόρριψη
            return JSONResponse(PHOTO_UNAVAILABLE, status_code=503)
        except RecognizerBusy:                              # ουρά γεμάτη: όχι απόρριψη, δεν μετρά στην αναστολή
            return JSONResponse(PHOTO_BUSY, status_code=503)
        except Exception:                                   # fail-closed
            reason = "error"
        finally:
            raw = None                                      # καμία αναφορά στα bytes μετά την επεξεργασία
    if reason is not None:
        if screening is not None:
            analysis_audit.record_screening(db, screening, pipeline.versions, now)
            reason = "content"                              # με κωδικό παιδιού: ούτε stage ούτε σκορ
        await run_in_threadpool(record_rejection, db, participant, reason, settings, now)
        return reject(reason)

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
    return _suggestions(items, analysis_id, recognized=getattr(pipeline.recognizer, "recognizes", True))


@router.post("/text", response_model=SuggestionsOut, summary="Προτάσεις τροφίμων από ελεύθερο κείμενο (τίποτα δεν αποθηκεύεται)")
def text(body: TextRequest, request: Request, participant: CurrentParticipant, db: DbDep, catalog: CatalogDep):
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


@router.delete("/{meal_id}", status_code=204, summary="Διαγραφή γεύματος (μόνο αν ALLOW_MEAL_DELETE=true)")
def delete(meal_id: uuid.UUID, participant: CurrentParticipant, db: DbDep, settings: SettingsDep, now: NowDep):
    try:
        meal_service.delete_meal(db, participant, meal_id, settings, now)
    except meal_service.MealError as e:
        raise _http(e) from None
    return Response(status_code=204)
