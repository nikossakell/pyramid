"""
app/db/models/help_message.py — μήνυμα του παιδιού προς την ερευνητική ομάδα και «διαβάστηκε» της κονσόλας
(Απόφαση 2026-12-14, docs/decisions/2026-12-13_admin_console.txt, σημείο 9).

help_messages: το ΜΟΝΟ ελεύθερο κείμενο παιδιού που αποθηκεύεται. Γράφεται μόνο από το POST /me/help-message, και
μόνο με help token: ο server το δίνει στο /ask ΜΟΝΟ όταν το παιδί πήρε μήνυμα υποστήριξης (κατηγορία high) και τα
αυτόματα alerts είναι ανοιχτά (υπάρχει ομάδα που το βλέπει). Συνδέεται με alert· εμφανίζεται μόνο στη σελίδα του alert
στην κονσόλα (με audit «help_messages_viewed»)· διαγράφεται με την ανάκληση συγκατάθεσης. Κανένα άλλο endpoint, email,
log ή audit δεν περιέχει το κείμενο. token_jti: μία αποστολή ανά μήνυμα υποστήριξης.

alert_reads: ποιος λογαριασμός κονσόλας άνοιξε ποιο alert και πότε (αναγνωσμένο / μη αναγνωσμένο, όπως στο email).
Ξαναγίνεται μη αναγνωσμένο με νέα δραστηριότητα του παιδιού ή του συστήματος (νέο σήμα, μήνυμα).
"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow

from ..base import Base

MAX_HELP_MESSAGE_CHARS = 500   # [*προς έγκριση]


class HelpMessage(Base):
    __tablename__ = "help_messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("participants.id"), index=True)
    alert_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("alerts.id"), index=True)
    token_jti: Mapped[str] = mapped_column(String(32), unique=True)
    text: Mapped[str] = mapped_column(String(MAX_HELP_MESSAGE_CHARS))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AlertRead(Base):
    __tablename__ = "alert_reads"

    alert_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("alerts.id"), primary_key=True)
    staff_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("staff.id"), primary_key=True)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
