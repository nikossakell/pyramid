"""
app/services/staff_service.py — είσοδος προσωπικού στην κονσόλα: κλειδί (βήμα 1) + υποχρεωτικό TOTP (βήμα 2).

Βήμα 1 (POST /auth/login, ίδιο endpoint με το παιδί): κλειδί προσωπικού, από IP του ADMIN_ALLOWED_CIDRS, ενεργός
λογαριασμός, όχι κλειδωμένος -> 200 {mfa_required, mfa_token (5 λεπτά, μία χρήση, aud=staff_mfa)}. Οτιδήποτε άλλο
(άλλη IP, ανενεργός, κλειδωμένος, χωρίς STAFF_TOTP_KEY) -> ΙΔΙΟ 401 με κάθε λάθος κλειδί, και μετρά στο όριο
αποτυχιών ανά IP. Ο λόγος γράφεται μόνο στο audit (staff_login_denied, με staff_id· ποτέ IP).

Βήμα 2 (POST /auth/staff/totp): pyotp με valid_window=1 (το προηγούμενο, το τρέχον και το επόμενο βήμα των 30 s).
Βήμα ίδιο ή παλαιότερο από το totp_last_step απορρίπτεται (επανάληψη κωδικού). STAFF_TOTP_MAX_FAILURES λάθη στη
σειρά -> κλείδωμα STAFF_LOCK_MINUTES. Επιτυχία -> JWT aud=admin, role, sub=staff_id, ADMIN_TOKEN_TTL_MINUTES.

Το μυστικό TOTP είναι στη βάση κρυπτογραφημένο (Fernet, STAFF_TOTP_KEY) και αποκρυπτογραφείται μόνο για τον έλεγχο.
Τίποτα από κλειδί, μυστικό, κωδικό ή token δεν γράφεται σε log ή audit (το audit.record αρνείται και τα κλειδιά τους).
"""
import hmac
import logging
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

import pyotp
from cryptography.fernet import Fernet, InvalidToken as FernetInvalid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core import audit
from app.core.clock import aware
from app.core.security import (InvalidToken, create_admin_token, create_mfa_token, decode_mfa_token,
                               normalize_staff_key, staff_key_hmac)
from app.db.models import Staff

log = logging.getLogger("pyramid.staff")
TOTP_DIGITS = 6
TOTP_INTERVAL = 30
TOTP_ISSUER = "PYRAMID"


class StaffAuthError(Exception):
    def __init__(self, status_code: int, detail: str, retry_after: Optional[int] = None):
        super().__init__(detail)
        self.status_code, self.detail, self.retry_after = status_code, detail, retry_after

    @property
    def headers(self) -> Optional[dict[str, str]]:
        return {"Retry-After": str(self.retry_after)} if self.retry_after is not None else None


MFA_EXPIRED = StaffAuthError(401, "mfa_expired")        # λήξη, ξαναχρησιμοποίηση ή άκυρο mfa_token: πίσω στο κλειδί
INVALID_CODE = StaffAuthError(401, "invalid_code")


def locked(retry_after: int) -> StaffAuthError:
    return StaffAuthError(429, "staff_locked", retry_after=retry_after)


# ---------------------------------------------------------------- μυστικό TOTP

def fernet(settings: Settings) -> Optional[Fernet]:
    key = settings.STAFF_TOTP_KEY
    if key is None:
        return None
    try:
        return Fernet(key.get_secret_value().encode())
    except (ValueError, TypeError):
        return None


def encrypt_secret(settings: Settings, secret: str) -> str:
    f = fernet(settings)
    if f is None:
        raise RuntimeError("STAFF_TOTP_KEY is missing or not a Fernet key")
    return f.encrypt(secret.encode("ascii")).decode("ascii")


def decrypt_secret(settings: Settings, token: str) -> Optional[str]:
    f = fernet(settings)
    if f is None:
        return None
    try:
        return f.decrypt(token.encode("ascii")).decode("ascii")
    except (FernetInvalid, ValueError):
        return None


def new_totp_secret() -> str:
    return pyotp.random_base32()               # 32 χαρακτήρες base32 = 160 bit


def provisioning_uri(secret: str, label: str) -> str:
    return pyotp.TOTP(secret, digits=TOTP_DIGITS, interval=TOTP_INTERVAL).provisioning_uri(
        name=label, issuer_name=TOTP_ISSUER)


def matching_step(secret: str, code: str, now: datetime, after_step: Optional[int] = None) -> Optional[int]:
    """Το βήμα TOTP (valid_window=1) στο οποίο αντιστοιχεί ο κωδικός, αν είναι νεότερο από το after_step· αλλιώς None."""
    code = (code or "").strip()
    if len(code) != TOTP_DIGITS or not code.isdigit():
        return None
    totp = pyotp.TOTP(secret, digits=TOTP_DIGITS, interval=TOTP_INTERVAL)
    current = totp.timecode(now)
    found = None
    for step in (current - 1, current, current + 1):          # χωρίς έξοδο νωρίς: ίδιος χρόνος για κάθε κωδικό
        if hmac.compare_digest(totp.generate_otp(step), code) and found is None:
            found = step
    if found is None or (after_step is not None and found <= after_step):
        return None
    return found


# ---------------------------------------------------------------- μία χρήση του mfa_token

class UsedMfaTokens:
    """jti των mfa_token που χρησιμοποιήθηκαν, μέχρι να λήξουν. In-memory (ένας worker, όπως το όριο login)."""

    def __init__(self):
        self._used: dict[str, int] = {}
        self._lock = threading.Lock()

    def _prune(self, now_ts: int) -> None:
        for jti in [j for j, exp in self._used.items() if exp < now_ts]:
            del self._used[jti]

    def is_used(self, jti: str, now: datetime) -> bool:
        with self._lock:
            self._prune(int(now.timestamp()))
            return jti in self._used

    def use(self, jti: str, exp: int, now: datetime) -> None:
        with self._lock:
            self._prune(int(now.timestamp()))
            self._used[jti] = exp


# ---------------------------------------------------------------- βήμα 1

@dataclass(frozen=True)
class MfaChallenge:
    mfa_token: str
    expires_in: int


def find_by_key(db: Session, settings: Settings, raw_key: str) -> tuple[bool, Optional[Staff]]:
    """(είναι μορφή κλειδιού προσωπικού, ο λογαριασμός αν βρέθηκε)."""
    key = normalize_staff_key(raw_key)
    if key is None:
        return False, None
    digest = staff_key_hmac(key, settings.ACCESS_KEY_PEPPER.get_secret_value())
    return True, db.scalar(select(Staff).where(Staff.key_hmac == digest))


def lock_remaining(staff: Staff, now: datetime) -> Optional[int]:
    until = aware(staff.locked_until)
    if until is None or until <= now:
        return None
    return max(1, int((until - now).total_seconds() + 0.999))


def denial_reason(staff: Staff, settings: Settings, client_ip: str, now: datetime) -> Optional[str]:
    if not settings.admin_ip_allowed(client_ip):
        return "network"
    if not staff.active:
        return "inactive"
    if lock_remaining(staff, now) is not None:
        return "locked"
    if fernet(settings) is None:
        return "not_configured"
    return None


def challenge(db: Session, settings: Settings, staff: Staff, now: datetime) -> MfaChallenge:
    token, _, expires_in = create_mfa_token(staff.id, settings.JWT_SECRET.get_secret_value(), now)
    audit.record(db, "staff_login_key_ok", None, staff_id=str(staff.id))
    db.commit()
    return MfaChallenge(token, expires_in)


# ---------------------------------------------------------------- βήμα 2

@dataclass(frozen=True)
class AdminSession:
    access_token: str
    expires_in: int
    role: str


def verify_totp(db: Session, settings: Settings, used: UsedMfaTokens, client_ip: str, mfa_token: str, code: str,
                now: datetime) -> AdminSession:
    if not settings.admin_ip_allowed(client_ip):
        raise MFA_EXPIRED
    try:
        staff_id, jti, exp = decode_mfa_token(mfa_token, settings.JWT_SECRET.get_secret_value())
    except InvalidToken:
        raise MFA_EXPIRED from None
    if exp <= now.timestamp() or used.is_used(jti, now):
        raise MFA_EXPIRED
    staff = db.get(Staff, staff_id)
    if staff is None or not staff.active:
        raise MFA_EXPIRED
    wait = lock_remaining(staff, now)
    if wait is not None:
        raise locked(wait)
    secret = decrypt_secret(settings, staff.totp_secret_enc)
    if secret is None:
        log.warning("staff_totp_unavailable", extra={"fields": {"reason": "decrypt_failed"}})
        raise MFA_EXPIRED

    step = matching_step(secret, code, now, after_step=staff.totp_last_step)
    if step is None:
        staff.failed_attempts = (staff.failed_attempts or 0) + 1
        audit.record(db, "staff_totp_failed", None, staff_id=str(staff.id), attempt=staff.failed_attempts)
        if staff.failed_attempts >= settings.STAFF_TOTP_MAX_FAILURES:
            staff.failed_attempts = 0
            staff.locked_until = now + timedelta(minutes=settings.STAFF_LOCK_MINUTES)
            audit.record(db, "staff_locked", None, staff_id=str(staff.id), minutes=settings.STAFF_LOCK_MINUTES)
            db.commit()
            raise locked(settings.STAFF_LOCK_MINUTES * 60)
        db.commit()
        raise INVALID_CODE

    used.use(jti, exp, now)
    staff.totp_last_step = step
    staff.failed_attempts = 0
    staff.locked_until = None
    token, expires_in = create_admin_token(staff.id, staff.role, settings.JWT_SECRET.get_secret_value(),
                                           settings.ADMIN_TOKEN_TTL_MINUTES, now)
    audit.record(db, "staff_login_ok", None, staff_id=str(staff.id))
    db.commit()
    return AdminSession(token, expires_in, staff.role)
