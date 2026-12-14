"""
app/db/models/alert.py — ειδοποιήσεις προς τον ερευνητή/εφημερεύοντα.

Μόνο κωδικός συμμετέχοντα, είδος, κατηγορία και προτεραιότητα· ΠΟΤΕ κείμενο συνομιλίας ή γεύματος, απόσπασμα ή
λέξη που ταίριαξε. Το note είναι ΜΙΑ σημείωση του ερευνητή για τη διαχείριση (π.χ. «ενημερώθηκε ο παιδίατρος»), όχι
περιεχόμενο του παιδιού.

Δημιουργία (Απόφαση 2026-12-13, docs/decisions/2026-12-13_admin_console.txt, σημεία 1-2· αντικαθιστά το «Κανένα
αυτόματο alert» της Τροποποίησης 4 του docs/backend_spec_v1.md, σύμφωνα με την Αρχιτεκτονική v0.4: έλεγχος ασφάλειας
εισόδου -> alerts κινδύνου, κωδικός + κατηγορία -> εφημερεύων ερευνητής):
  - χειροκίνητα με scripts/create_alert.py (source=manual)·
  - αυτόματα από τον έλεγχο κινδύνου του /ask και του /meals/text (source=auto, app/services/risk_alerts.py), ΜΟΝΟ με
    RISK_AUTO_ALERTS_ENABLED=true (προεπιλογή false μέχρι να εγκρίνει ο παιδίατρος το λεξικό).
Κράτηση ανατροφοδότησης: kind=safety, status≠closed ΚΑΙ blocks_feedback -> καμία ανατροφοδότηση πρόσληψης στο παιδί
(/feedback/today). Προτεραιότητα high: blocks_feedback από την αρχή (ο κανόνας που υπήρχε). Αυτόματο medium:
blocks_feedback=false μέχρι να το κλιμακώσει άνθρωπος (POST /admin/alerts/{id}/escalate).

alert_events: το χρονολόγιο κάθε alert (οθόνη A02), append-only όπως το audit_log (ORM, triggers της μετάβασης 004,
μία συνάρτηση εγγραφής: alert_service.record_event). Μόνο είδος γεγονότος, καταστάσεις και χρόνος· ΠΟΤΕ το κείμενο
της σημείωσης. Τα γράφει μόνο το app/services/alert_service.py.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Uuid, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow

from ..base import Base
from .append_only import append_only
from .enums import ActorRole, AlertEventType, AlertKind, AlertSeverity, AlertSource, AlertStatus, check_in

MAX_NOTE_CHARS = 500   # ΠΡΟΣΧΕΔΙΟ


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # NULL μόνο μετά από ανάκληση συγκατάθεσης (μετάβαση 007): το alert μένει ως καταγραφή ασφάλειας, αποσυνδεδεμένο.
    participant_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("participants.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    category: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default=AlertStatus.NEW.value)
    severity: Mapped[str] = mapped_column(String(8), default=AlertSeverity.HIGH.value,
                                          server_default=AlertSeverity.HIGH.value)
    source: Mapped[str] = mapped_column(String(8), default=AlertSource.MANUAL.value,
                                        server_default=AlertSource.MANUAL.value)
    blocks_feedback: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    note: Mapped[Optional[str]] = mapped_column(String(MAX_NOTE_CHARS))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (
        CheckConstraint(check_in("kind", AlertKind), name="kind"),
        CheckConstraint(check_in("status", AlertStatus), name="status"),
        CheckConstraint(check_in("severity", AlertSeverity), name="severity"),
        CheckConstraint(check_in("source", AlertSource), name="source"),
    )


class AlertEvent(Base):
    __tablename__ = "alert_events"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    alert_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("alerts.id"), index=True)
    event: Mapped[str] = mapped_column(String(16))
    from_status: Mapped[Optional[str]] = mapped_column(String(16))     # μόνο στο status_changed
    to_status: Mapped[Optional[str]] = mapped_column(String(16))       # created: η αρχική· note_updated: η τρέχουσα
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    actor_role: Mapped[Optional[str]] = mapped_column(String(8))       # pi | oncall | system· null: CLI ή πριν τη 010
    count: Mapped[Optional[int]] = mapped_column(Integer)              # μόνο repeat_signal: σήματα συνολικά

    __table_args__ = (
        CheckConstraint(check_in("event", AlertEventType), name="event"),
        CheckConstraint(check_in("from_status", AlertStatus), name="from_status"),
        CheckConstraint(check_in("to_status", AlertStatus), name="to_status"),
        CheckConstraint(check_in("actor_role", ActorRole), name="actor_role"),
    )


append_only(AlertEvent)
