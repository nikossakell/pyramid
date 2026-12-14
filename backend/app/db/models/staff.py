"""
app/db/models/staff.py — λογαριασμοί προσωπικού της κονσόλας (Κύριος Ερευνητής, εφημερεύων).

Χωριστά από τους participants: το προσωπικό δεν εμφανίζεται ποτέ σε δεδομένα της μελέτης, εξαγωγές, κανόνες, κάρτες
ή νυχτερινές εργασίες. Δημιουργία και αλλαγές ΜΟΝΟ με scripts/staff.py (κανένα endpoint εγγραφής).
- label: σύντομο ψευδώνυμο λογαριασμού (π.χ. «pi», «oncall-1»), όχι όνομα· δεν εμφανίζεται στο χρονολόγιο των alerts.
- key_hmac: HMAC του κλειδιού (security.staff_key_hmac)· το κλειδί εμφανίζεται μία φορά στη δημιουργία.
- totp_secret_enc: το μυστικό TOTP κρυπτογραφημένο με STAFF_TOTP_KEY (Fernet)· ποτέ σε log, audit ή απάντηση.
- totp_last_step: το τελευταίο βήμα TOTP (30 s) που έγινε δεκτό· ίδιο ή παλαιότερο βήμα απορρίπτεται (επανάληψη).
- active=false μέχρι να επιβεβαιωθεί ο πρώτος κωδικός στη δημιουργία· staff-disable το ξανακάνει false.
- failed_attempts / locked_until: λάθος κωδικοί στη σειρά, κλείδωμα STAFF_LOCK_MINUTES μετά από STAFF_TOTP_MAX_FAILURES.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow

from ..base import Base
from .enums import StaffRole, check_in

MAX_LABEL_CHARS = 32


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(MAX_LABEL_CHARS), unique=True)
    role: Mapped[str] = mapped_column(String(8))
    key_hmac: Mapped[str] = mapped_column(String(64), unique=True)
    totp_secret_enc: Mapped[str] = mapped_column(Text)
    totp_last_step: Mapped[Optional[int]] = mapped_column(BigInteger)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (CheckConstraint(check_in("role", StaffRole), name="role"),)
