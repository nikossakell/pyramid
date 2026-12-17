"""
GET/PATCH /me — ΜΟΝΟ {arm, avatar_id, photo_available, photo_status, favourite_food}. Καμία άλλη πληροφορία για το παιδί.
favourite_food (Απόφαση 2026-12-17): {food_id, name_el, food_group, about_el} ή null. Το PATCH δέχεται favourite_food_id
(food_id του καταλόγου, όχι ελεύθερο κείμενο) ΜΙΑ φορά: ίδια τιμή ξανά = εντάξει, άλλη = 409 favourite_already_set.
POST /me/withdraw — ανάκληση συγκατάθεσης και διαγραφή λογαριασμού (Απόφαση 2026-12-13, docs/withdrawal.md).
POST /me/help-message — μήνυμα του παιδιού προς την ερευνητική ομάδα, μόνο με help token από μήνυμα υποστήριξης του
  /ask (Απόφαση 2026-12-14· app/services/help_messages.py).

photo_status: "unavailable" αν δεν υπάρχει ρυθμισμένη διαδρομή φωτογραφίας (PHOTO_CONTENT_FILTER=real και PHOTO_RECOGNIZER=olivegemma, μοντέλα φορτωμένα)·
αλλιώς "suspended" αν ο κωδικός είναι σε αναστολή φωτογραφίας· αλλιώς "available". photo_available = "available".
"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Response

from app.core import audit
from app.db.models import Participant
from app.dependencies import CurrentParticipant, DbDep, NowDep, OptionalCatalogDep, SettingsDep
from app.schemas.food import FoodAboutOut
from app.schemas.me import HelpMessageOut, HelpMessageRequest, MeResponse, MeUpdate, WithdrawRequest
from app.services import help_messages, withdrawal_service
from app.services.food_catalog import FoodCatalog
from app.services.food_info import food_about
from app.services.auth_service import LoginError
from app.services.suggestion_service import photo_status

router = APIRouter(tags=["me"])


def _me(participant: Participant, request: Request, now: datetime, catalog: Optional[FoodCatalog]) -> MeResponse:
    status = photo_status(participant, request.app.state.photo_pipeline, now)
    fav = None
    if participant.favourite_food_id and catalog is not None:
        info = food_about(catalog, participant.favourite_food_id, request.app.state.references)
        fav = FoodAboutOut(**info) if info else None
    return MeResponse(arm=participant.arm, avatar_id=participant.avatar_id, photo_available=status == "available",
                      photo_status=status, favourite_food=fav)


@router.get("/me", response_model=MeResponse,
            summary="Το προφίλ μου (ομάδα, avatar, κατάσταση φωτογραφίας, αγαπημένο φαγητό)")
def get_me(request: Request, participant: CurrentParticipant, now: NowDep, catalog: OptionalCatalogDep):
    return _me(participant, request, now, catalog)


@router.patch("/me", response_model=MeResponse,
              summary="Αλλαγή avatar (κλειστή λίστα) ή αγαπημένο φαγητό (food_id, μία φορά)",
              responses={409: {"description": "Το αγαπημένο φαγητό έχει ήδη οριστεί (μπαίνει μία φορά)",
                               "content": {"application/json": {"example": {"detail": "favourite_already_set"}}}},
                         422: {"description": "Άγνωστο avatar ή τρόφιμο εκτός καταλόγου",
                               "content": {"application/json": {"example": {"detail": "unknown_food"}}}}})
def update_me(body: MeUpdate, request: Request, participant: CurrentParticipant, db: DbDep, settings: SettingsDep,
              now: NowDep, catalog: OptionalCatalogDep):
    fields = body.model_fields_set
    if not fields:
        raise HTTPException(422, "nothing_to_update")
    if "avatar_id" in fields:
        if body.avatar_id is not None and body.avatar_id not in settings.avatar_ids:
            raise HTTPException(422, "unknown_avatar")
    fav = body.favourite_food_id if "favourite_food_id" in fields else None
    if "favourite_food_id" in fields:
        if fav is None or catalog is None or catalog.get(fav) is None:
            raise HTTPException(422, "unknown_food")
        if participant.favourite_food_id not in (None, fav):
            raise HTTPException(409, "favourite_already_set")
    if "avatar_id" in fields:
        participant.avatar_id = body.avatar_id
        audit.record(db, "avatar_changed", participant.id, avatar_id=body.avatar_id)
    if fav is not None and participant.favourite_food_id != fav:
        participant.favourite_food_id = fav
        audit.record(db, "favourite_food_set", participant.id, food_id=fav)
    db.commit()
    return _me(participant, request, now, catalog)


@router.post("/me/withdraw", status_code=204, response_class=Response,
             summary="Ανάκληση συγκατάθεσης: διαγραφή λογαριασμού και όλων των δεδομένων μελέτης (με το κλειδί πρόσβασης)",
             responses={204: {"description": "Έγινε. Κάθε token του συμμετέχοντα δίνει πλέον 401, το κλειδί δεν μπαίνει."},
                        403: {"description": "Το κλειδί δεν είναι του συμμετέχοντα του token (μετρά ως αποτυχία login)",
                              "content": {"application/json": {"example": {"detail": "key_mismatch"}}}},
                        429: {"description": "Πολλές αποτυχίες από την ίδια IP (ίδιο όριο με το login)· Retry-After",
                              "headers": {"Retry-After": {"schema": {"type": "integer"}}},
                              "content": {"application/json": {"example": {"detail": "too_many_attempts"}}}}})
def withdraw(body: WithdrawRequest, request: Request, participant: CurrentParticipant, db: DbDep, settings: SettingsDep,
             now: NowDep):
    client_ip = request.client.host if request.client else "unknown"
    try:
        withdrawal_service.withdraw(db, participant, body.access_key, settings, request.app.state.login_limiter,
                                    client_ip, now)
    except LoginError as e:
        raise HTTPException(e.status_code, e.detail, headers=e.headers) from None
    return Response(status_code=204)


@router.post("/me/help-message", status_code=201, response_model=HelpMessageOut,
             summary="Μήνυμα του παιδιού προς την ερευνητική ομάδα (μόνο μετά από μήνυμα υποστήριξης του Βοηθού)",
             responses={403: {"description": "Λάθος help token ή token άλλου παιδιού",
                              "content": {"application/json": {"example": {"detail": "invalid_token"}}}},
                        404: {"description": "Τα αυτόματα alerts είναι κλειστά (RISK_AUTO_ALERTS_ENABLED=false)",
                              "content": {"application/json": {"example": {"detail": "not_available"}}}},
                        409: {"description": "Έχει ήδη σταλεί μήνυμα με αυτό το token",
                              "content": {"application/json": {"example": {"detail": "already_sent"}}}},
                        410: {"description": "Το token έληξε (24 ώρες)",
                              "content": {"application/json": {"example": {"detail": "expired"}}}},
                        429: {"description": "HELP_MESSAGE_MAX_PER_DAY μηνύματα σε 24 ώρες",
                              "content": {"application/json": {"example": {"detail": "help_limit"}}}}})
def help_message(body: HelpMessageRequest, participant: CurrentParticipant, db: DbDep, settings: SettingsDep,
                 now: NowDep):
    try:
        help_messages.submit(db, settings, participant, body.token, body.text, now)
    except help_messages.HelpMessageError as e:
        raise HTTPException(e.status_code, e.detail) from None
    return HelpMessageOut()
