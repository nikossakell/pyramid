"""
POST /auth/login — κλειδί πρόσβασης -> JWT. Δεν υπάρχει εγγραφή μέσω API (μόνο scripts/create_participant.py και, για
το προσωπικό, scripts/staff.py). Κλειδί προσωπικού -> {mfa_required, mfa_token}, μετά POST /auth/staff/totp.
"""
from typing import Union

from fastapi import APIRouter, HTTPException, Request

from app.dependencies import DbDep, NowDep, SettingsDep
from app.schemas.auth import (AdminTokenResponse, LoginRequest, MfaChallengeResponse, StaffTotpRequest,
                              TokenResponse)
from app.services import auth_service, staff_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Union[TokenResponse, MfaChallengeResponse], summary="Κλειδί πρόσβασης -> JWT",
             responses={401: {"description": "Ίδια απάντηση για κάθε αποτυχία",
                              "content": {"application/json": {"example": {"detail": "invalid_credentials"}}}},
                        403: {"description": "Ομάδα ελέγχου πριν το CONTROL_ACCESS_FROM (not_yet_available) ή τέλος "
                                             "μελέτης για την ομάδα παρέμβασης (study_ended)",
                              "content": {"application/json": {"examples": {
                                  "control": {"summary": "Ομάδα ελέγχου", "value": {"detail": "not_yet_available"}},
                                  "study_ended": {"summary": "Τέλος μελέτης (S19)", "value": {"study_ended": True}}}}}},
                        429: {"description": "Πολλές αποτυχίες από την ίδια IP· Retry-After: δευτερόλεπτα αναμονής",
                              "headers": {"Retry-After": {"schema": {"type": "integer"},
                                                          "description": "Δευτερόλεπτα μέχρι να επιτραπεί νέα δοκιμή"}},
                              "content": {"application/json": {"example": {"detail": "too_many_attempts"}}}}})
def login(body: LoginRequest, request: Request, db: DbDep, settings: SettingsDep, now: NowDep):
    client_ip = request.client.host if request.client else "unknown"
    try:
        result = auth_service.login(db, settings, request.app.state.login_limiter, client_ip, body.access_key, now)
    except auth_service.LoginError as e:
        raise HTTPException(e.status_code, e.detail, headers=e.headers) from None
    if isinstance(result, staff_service.MfaChallenge):
        return MfaChallengeResponse(mfa_token=result.mfa_token, expires_in=result.expires_in)
    return TokenResponse(access_token=result.access_token, expires_in=result.expires_in)


@router.post("/staff/totp", response_model=AdminTokenResponse, summary="Κονσόλα, βήμα 2: κωδικός TOTP -> token κονσόλας",
             responses={401: {"description": "invalid_code (λάθος ή ξαναχρησιμοποιημένος κωδικός) ή mfa_expired "
                                             "(λήξη / άκυρο / χρησιμοποιημένο mfa_token: πίσω στο κλειδί)"},
                        429: {"description": "staff_locked: κλείδωμα μετά από πολλά λάθη· Retry-After δευτερόλεπτα"}})
def staff_totp(body: StaffTotpRequest, request: Request, db: DbDep, settings: SettingsDep, now: NowDep):
    client_ip = request.client.host if request.client else "unknown"
    try:
        s = staff_service.verify_totp(db, settings, request.app.state.used_mfa_tokens, client_ip, body.mfa_token,
                                      body.code, now)
    except staff_service.StaffAuthError as e:
        raise HTTPException(e.status_code, e.detail, headers=e.headers) from None
    return AdminTokenResponse(access_token=s.access_token, expires_in=s.expires_in, role=s.role)
