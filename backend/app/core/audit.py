"""
app/core/audit.py — εγγραφή στο audit log (Κανόνας 5, R5).

record() προσθέτει μία γραμμή· το commit το κάνει ο καλών, στην ίδια συναλλαγή με την ενέργεια που καταγράφει.
Αρνείται (ValueError) payload με bytes οποιουδήποτε τύπου ή με κλειδιά που θα μπορούσαν να κρατούν κλειδί
πρόσβασης, token ή εικόνα, ώστε ένα λάθος στον κώδικα να σπάσει στα tests αντί να γράψει κάτι τέτοιο.

Ανάγνωση (Απόφαση 2026-12-13, σημείο 3· συμβατό με το docs/dpia.md): το audit είναι και λειτουργικό, αλλά
  - ένα HTTP endpoint διαβάζει ΜΟΝΟ γεγονότα του ENDPOINT_READABLE_EVENTS και ΜΟΝΟ μέσω του latest_for_endpoint()·
    κανένα module του app/api δεν αγγίζει απευθείας το AuditLog (tests/api/test_audit_allow_list.py)·
  - τα γεγονότα εξόδου μοντέλου και φίλτρου (NEVER_ENDPOINT_EVENTS) δεν τα διαβάζει ποτέ endpoint·
  - εσωτερικοί μετρητές / αναζητήσεις των services (INTERNAL_READERS) διαβάζουν το audit χωρίς να επιστρέφουν
    γραμμές ή payload σε κανέναν (docs/database.md, «Ποιος διαβάζει το audit_log»).
"""
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditLog

FORBIDDEN_KEYS = frozenset({
    "key", "access_key", "key_hmac", "token", "access_token", "jwt", "authorization", "password", "secret",
    "image", "image_bytes", "photo", "photo_bytes", "body", "raw",
})


# Τα μόνα γεγονότα που επιτρέπεται να διαβάσει HTTP endpoint (λειτουργικά, χωρίς έξοδο μοντέλου).
ENDPOINT_READABLE_EVENTS = frozenset({
    "photo_suspended",        # /admin/photo-suspensions: το n_rejections γράφεται στο payload τη στιγμή της αναστολής
    "consent_withdrawn",      # ανάκληση συγκατάθεσης (το /admin/withdrawals διαβάζει σήμερα τον πίνακα withdrawals)
})
# Έξοδος μοντέλου και φίλτρου φωτογραφίας: ποτέ από endpoint (DPIA· πρόσβαση μόνο με εξαγωγή από τη βάση).
NEVER_ENDPOINT_EVENTS = frozenset({"photo_processed", "text_processed", "suggestion_outcome", "photo_rejected",
                                   "screening_rejected"})
# Εσωτερικές αναγνώσεις των services: module -> γεγονότα. Δεν εκτίθενται (καμία γραμμή ή payload σε απάντηση).
INTERNAL_READERS: dict[str, frozenset[str]] = {
    "app.services.suggestion_service": frozenset({"photo_rejected"}),            # όριο απορρίψεων φωτογραφίας
    "app.services.ask_service": frozenset({"ask"}),                              # όριο ερωτήσεων Βοηθού ανά ημέρα
    "app.services.feedback_service": frozenset({"feedback_generation"}),         # επαναλήψεις παραγωγής LLM
    "app.services.analysis_audit": frozenset({"photo_processed", "text_processed"}),   # analysis_id -> suggestion_outcome
    "app.services.risk_alerts": frozenset({"risk_signal"}),                     # σήματα medium στο παράθυρο ([*παιδίατρος])
}


class AuditReadNotAllowed(RuntimeError):
    pass


def latest_for_endpoint(db: Session, event: str, participant_id: uuid.UUID) -> Optional[AuditLog]:
    """Η πιο πρόσφατη γραμμή ενός γεγονότος του ENDPOINT_READABLE_EVENTS για τον κωδικό (ή None)."""
    if event not in ENDPOINT_READABLE_EVENTS:
        raise AuditReadNotAllowed(f"endpoints may not read audit event {event!r}")
    return db.scalar(select(AuditLog).where(AuditLog.participant_id == participant_id, AuditLog.event == event)
                     .order_by(AuditLog.id.desc()).limit(1))


def _check(value: Any, path: str) -> None:
    if isinstance(value, (bytes, bytearray, memoryview)):
        raise ValueError(f"audit payload must not contain bytes ({path})")
    if isinstance(value, dict):
        for k, v in value.items():
            if str(k).lower() in FORBIDDEN_KEYS:
                raise ValueError(f"audit payload key not allowed: {path}.{k}")
            _check(v, f"{path}.{k}")
    elif isinstance(value, (list, tuple, set, frozenset)):
        for i, v in enumerate(value):
            _check(v, f"{path}[{i}]")


def record(db: Session, event: str, participant_id: Optional[uuid.UUID] = None, **payload: Any) -> AuditLog:
    _check(payload, event)
    row = AuditLog(event=event, participant_id=participant_id, payload=payload)
    db.add(row)
    return row


def record_unlinked(db: Session, event: str, now: datetime, **payload: Any) -> AuditLog:
    """Εγγραφή χωρίς κωδικό παιδιού, που δεν συνδέεται με άλλη γραμμή μέσω ts ή id. Οι τιμές δίνονται στο INSERT (το
    append-only δεν αλλάζει): ts = μόνο ημερομηνία (00:00 UTC)· id = τυχαίο αρνητικό, ώστε να μην είναι διαδοχικό με
    τη γραμμή του παιδιού, να μην αφήνει κενό στην ακολουθία της PostgreSQL και να μη συμπίπτει με τα θετικά id της."""
    _check(payload, event)
    day = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    row = AuditLog(id=-1 - secrets.randbelow(2**63 - 1), ts=day, event=event, participant_id=None, payload=payload)
    db.add(row)
    return row
