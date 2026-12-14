"""
app/core/security.py — κλειδιά πρόσβασης και JWT.

Κλειδί πρόσβασης: 12 τυχαίοι χαρακτήρες Crockford base32 (5 bit ο καθένας = 60 bit), σε μορφή XXXX-XXXX-XXXX.
Εμφανίζεται ΜΙΑ φορά, όταν δημιουργείται (scripts/create_participant.py). Στη βάση μόνο
HMAC-SHA256(ACCESS_KEY_PEPPER, κανονικοποιημένο κλειδί). Τα κλειδιά είναι τυχαία με υψηλή εντροπία, άρα δεν
χρειάζεται αργό hash (argon2): χωρίς το pepper, που δεν είναι στη βάση, το HMAC δεν αντιστρέφεται, και με
2^60 πιθανά κλειδιά η μαζική δοκιμή είναι ανέφικτη.

Κανονικοποίηση (Crockford): κεφαλαία, χωρίς παύλες/κενά, I/L -> 1, O -> 0, ώστε ένα παιδί που γράφει «o» αντί
για «0» να μπαίνει κανονικά.

JWT: HS256, sub = pseudonym_id, tv = token_version, iat, exp. Αύξηση του token_version ακυρώνει όλα τα tokens.

Προσωπικό (κονσόλα, docs/admin_console.md): κλειδί 28 χαρακτήρων Crockford (140 bit, XXXX-…-XXXX) με HMAC σε
χωριστό πεδίο ονομάτων («staff:»), ώστε ποτέ να μη συμπίπτει με κλειδί παιδιού. Δύο ακόμα είδη JWT, που ξεχωρίζουν
με το aud: «staff_mfa» (5 λεπτά, μόνο για το POST /auth/staff/totp, μία χρήση) και «admin» (το token της κονσόλας).
Το token παιδιού δεν έχει aud: ένα token με aud απορρίπτεται στα endpoints του παιδιού και αντίστροφα.
"""
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Optional

import jwt

CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
KEY_GROUPS, KEY_GROUP_LEN = 3, 4
KEY_LEN = KEY_GROUPS * KEY_GROUP_LEN          # 12 χαρακτήρες x 5 bit = 60 bit
KEY_BITS = KEY_LEN * 5
_CONFUSABLE = str.maketrans({"I": "1", "L": "1", "O": "0"})
JWT_ALGORITHM = "HS256"
STAFF_KEY_GROUPS = 7
STAFF_KEY_LEN = STAFF_KEY_GROUPS * KEY_GROUP_LEN    # 28 χαρακτήρες x 5 bit = 140 bit (≥ 128)
STAFF_KEY_BITS = STAFF_KEY_LEN * 5
AUD_ADMIN = "admin"
AUD_STAFF_MFA = "staff_mfa"
AUD_HELP = "help_message"                     # μήνυμα παιδιού προς την ομάδα: μόνο μετά από μήνυμα υποστήριξης
HELP_TOKEN_TTL_SECONDS = 24 * 3600            # [*SOP] πόσο μένει ανοιχτό το πλαίσιο μηνύματος
MFA_TOKEN_TTL_SECONDS = 300


class InvalidToken(Exception):
    pass


def _generate(length: int) -> str:
    raw = "".join(secrets.choice(CROCKFORD) for _ in range(length))
    return "-".join(raw[i:i + KEY_GROUP_LEN] for i in range(0, length, KEY_GROUP_LEN))


def generate_access_key() -> str:
    return _generate(KEY_LEN)


def generate_staff_key() -> str:
    return _generate(STAFF_KEY_LEN)


def _normalize(raw: str, length: int) -> Optional[str]:
    if not isinstance(raw, str) or len(raw) > 64:
        return None
    s = "".join(raw.split()).replace("-", "").upper().translate(_CONFUSABLE)
    if len(s) != length or any(c not in CROCKFORD for c in s):
        return None
    return s


def normalize_access_key(raw: str) -> Optional[str]:
    """Κανονική μορφή (12 χαρακτήρες, χωρίς παύλες) ή None αν δεν είναι έγκυρο κλειδί."""
    return _normalize(raw, KEY_LEN)


def normalize_staff_key(raw: str) -> Optional[str]:
    """Κανονική μορφή κλειδιού προσωπικού (28 χαρακτήρες) ή None."""
    return _normalize(raw, STAFF_KEY_LEN)


def key_hmac(normalized_key: str, pepper: str) -> str:
    return hmac.new(pepper.encode("utf-8"), normalized_key.encode("ascii"), hashlib.sha256).hexdigest()


def staff_key_hmac(normalized_key: str, pepper: str) -> str:
    return hmac.new(pepper.encode("utf-8"), b"staff:" + normalized_key.encode("ascii"), hashlib.sha256).hexdigest()


def create_access_token(participant_id: uuid.UUID, token_version: int, secret: str, ttl_minutes: int,
                        now: datetime) -> tuple[str, int]:
    exp = now + timedelta(minutes=ttl_minutes)
    payload = {"sub": str(participant_id), "tv": token_version, "iat": int(now.timestamp()), "exp": int(exp.timestamp())}
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM), ttl_minutes * 60


def decode_access_token(token: str, secret: str) -> tuple[uuid.UUID, int]:
    try:
        claims = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM], options={"require": ["sub", "tv", "exp"]})
        if "aud" in claims:                        # token προσωπικού: ποτέ στα endpoints του παιδιού
            raise InvalidToken("audience")
        tv = claims["tv"]
        if not isinstance(tv, int) or isinstance(tv, bool):
            raise InvalidToken("bad tv")
        return uuid.UUID(claims["sub"]), tv
    except (jwt.PyJWTError, ValueError, TypeError) as e:
        raise InvalidToken(type(e).__name__) from e


def _encode(claims: dict, secret: str) -> str:
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)


def _decode(token: str, secret: str, audience: str, required: list[str], check_time: bool = True) -> dict:
    options = {"require": ["sub", "aud", "exp", *required]}
    if not check_time:                         # ο καλών ελέγχει τη λήξη με το ρολόι της εφαρμογής
        options.update(verify_exp=False, verify_iat=False, verify_nbf=False)
    try:
        return jwt.decode(token, secret, algorithms=[JWT_ALGORITHM], audience=audience, options=options)
    except jwt.PyJWTError as e:
        raise InvalidToken(type(e).__name__) from e


def create_mfa_token(staff_id: uuid.UUID, secret: str, now: datetime) -> tuple[str, str, int]:
    """(token, jti, expires_in): το δεύτερο βήμα της εισόδου προσωπικού. Μία χρήση (ο server κρατά τα jti που χρησιμοποιήθηκαν)."""
    jti = secrets.token_urlsafe(16)
    exp = now + timedelta(seconds=MFA_TOKEN_TTL_SECONDS)
    claims = {"sub": str(staff_id), "aud": AUD_STAFF_MFA, "jti": jti, "iat": int(now.timestamp()),
              "exp": int(exp.timestamp())}
    return _encode(claims, secret), jti, MFA_TOKEN_TTL_SECONDS


def decode_mfa_token(token: str, secret: str) -> tuple[uuid.UUID, str, int]:
    """(staff_id, jti, exp). Η λήξη ΔΕΝ ελέγχεται εδώ: ο καλών τη συγκρίνει με το ίδιο ρολόι που ελέγχει τον κωδικό TOTP."""
    claims = _decode(token, secret, AUD_STAFF_MFA, ["jti"], check_time=False)
    try:
        return uuid.UUID(claims["sub"]), str(claims["jti"]), int(claims["exp"])
    except (ValueError, TypeError) as e:
        raise InvalidToken(type(e).__name__) from e


def create_admin_token(staff_id: uuid.UUID, role: str, secret: str, ttl_minutes: int,
                       now: datetime) -> tuple[str, int]:
    exp = now + timedelta(minutes=ttl_minutes)
    claims = {"sub": str(staff_id), "aud": AUD_ADMIN, "role": role, "iat": int(now.timestamp()),
              "exp": int(exp.timestamp())}
    return _encode(claims, secret), ttl_minutes * 60


def decode_admin_token(token: str, secret: str) -> tuple[uuid.UUID, str]:
    claims = _decode(token, secret, AUD_ADMIN, ["role"])
    try:
        return uuid.UUID(claims["sub"]), str(claims["role"])
    except (ValueError, TypeError) as e:
        raise InvalidToken(type(e).__name__) from e


def create_help_token(participant_id: uuid.UUID, categories: list[str], secret: str, now: datetime) -> tuple[str, str]:
    """(token, jti): το δίνει το /ask μαζί με το μήνυμα υποστήριξης· αποδεικνύει στο POST /me/help-message ότι το
    παιδί είδε πραγματικά μήνυμα υψηλού κινδύνου. Μία αποστολή ανά token (help_messages.token_jti)."""
    jti = secrets.token_urlsafe(16)
    exp = now + timedelta(seconds=HELP_TOKEN_TTL_SECONDS)
    claims = {"sub": str(participant_id), "aud": AUD_HELP, "jti": jti, "cats": list(categories),
              "iat": int(now.timestamp()), "exp": int(exp.timestamp())}
    return _encode(claims, secret), jti


def decode_help_token(token: str, secret: str) -> tuple[uuid.UUID, str, list[str], int]:
    """(participant_id, jti, κατηγορίες, exp). Η λήξη ελέγχεται από τον καλώντα με το ρολόι της εφαρμογής."""
    claims = _decode(token, secret, AUD_HELP, ["jti", "cats"], check_time=False)
    try:
        cats = claims["cats"]
        if not isinstance(cats, list) or not all(isinstance(c, str) for c in cats):
            raise TypeError("cats")
        return uuid.UUID(claims["sub"]), str(claims["jti"]), cats, int(claims["exp"])
    except (ValueError, TypeError) as e:
        raise InvalidToken(type(e).__name__) from e
