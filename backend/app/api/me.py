"""
GET/PATCH /me — ΜΟΝΟ {arm, avatar_id, photo_available, photo_status}. Καμία άλλη πληροφορία για το παιδί.
POST /me/withdraw — ανάκληση συγκατάθεσης και διαγραφή λογαριασμού (Απόφαση 2026-12-13, docs/withdrawal.md).

photo_status: "unavailable" αν δεν υπάρχει ρυθμισμένη διαδρομή φωτογραφίας (PHOTO_CONTENT_FILTER=real και PHOTO_RECOGNIZER=olivegemma, μοντέλα φορτωμένα)·
αλλιώς "suspended" αν ο κωδικός είναι σε αναστολή φωτογραφίας· αλλιώς "available". photo_available = "available".
"""
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, Response

from app.core import audit
from app.db.models import Participant
from app.dependencies import CurrentParticipant, DbDep, NowDep, SettingsDep
from app.schemas.me import MeResponse, MeUpdate, WithdrawRequest
from app.services import withdrawal_service
from app.services.auth_service import LoginError
from app.services.suggestion_service import photo_status

router = APIRouter(tags=["me"])


def _me(participant: Participant, request: Request, now: datetime) -> MeResponse:
    status = photo_status(participant, request.app.state.photo_pipeline, now)
    return MeResponse(arm=participant.arm, avatar_id=participant.avatar_id, photo_available=status == "available",
                      photo_status=status)


@router.get("/me", response_model=MeResponse, summary="Το προφίλ μου (ομάδα, avatar, κατάσταση φωτογραφίας)")
def get_me(request: Request, participant: CurrentParticipant, now: NowDep):
    return _me(participant, request, now)


@router.patch("/me", response_model=MeResponse, summary="Αλλαγή avatar (μόνο από κλειστή λίστα)")
def update_me(body: MeUpdate, request: Request, participant: CurrentParticipant, db: DbDep, settings: SettingsDep,
              now: NowDep):
    if body.avatar_id is not None and body.avatar_id not in settings.avatar_ids:
        raise HTTPException(422, "unknown_avatar")
    participant.avatar_id = body.avatar_id
    audit.record(db, "avatar_changed", participant.id, avatar_id=body.avatar_id)
    db.commit()
    return _me(participant, request, now)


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
