"""
app/services/alert_service.py — δημιουργία και αλλαγή alerts, με χρονολόγιο (alert_events, οθόνη A02).

Ο ΜΟΝΟΣ κώδικας που γράφει alerts και alert_events: scripts/create_alert.py, το admin API και ο έλεγχος κινδύνου
(app/services/risk_alerts.py, αυτόματα alerts από 2026-12-13) και το μήνυμα του παιδιού (help_messages.py) περνούν από εδώ, ώστε κάθε δημιουργία και κάθε αλλαγή
να αφήνει γεγονός. Το γεγονός κρατά μόνο είδος, καταστάσεις, χρόνο, ρόλο (pi | oncall | system, ποτέ label) και
πλήθος σημάτων· το κείμενο της σημείωσης μένει μόνο στο alerts.note (δεν μπαίνει ούτε στο event ούτε στο audit). Το
staff_id γράφεται μόνο στο audit (λογοδοσία). Το commit το κάνει ο καλών, στην ίδια συναλλαγή.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import audit
from app.core.clock import aware, utcnow
from app.db.models import Alert, AlertEvent, AlertRead
from app.db.models.enums import (ActorRole, AlertEventType, AlertSeverity, AlertSource, AlertStatus,
                                 NotificationKind)
from app.services import alert_notifications


def record_event(db: Session, alert: Alert, event: AlertEventType, from_status: Optional[str] = None,
                 to_status: Optional[str] = None, at: Optional[datetime] = None, actor_role: Optional[str] = None,
                 count: Optional[int] = None) -> AlertEvent:
    """Η μία συνάρτηση εγγραφής του alert_events: σταθερές στήλες, καμία θέση για ελεύθερο κείμενο."""
    row = AlertEvent(alert_id=alert.id, event=AlertEventType(event).value,
                     from_status=AlertStatus(from_status).value if from_status is not None else None,
                     to_status=AlertStatus(to_status).value if to_status is not None else None, at=at or utcnow(),
                     actor_role=ActorRole(actor_role).value if actor_role is not None else None,
                     count=int(count) if count is not None else None)
    db.add(row)
    return row


def create_alert(db: Session, participant_id: uuid.UUID, kind: str, category: str, note: Optional[str] = None,
                 now: Optional[datetime] = None, severity: str = AlertSeverity.HIGH.value,
                 source: str = AlertSource.MANUAL.value, blocks_feedback: bool = True,
                 actor_role: Optional[str] = None) -> Alert:
    alert = Alert(participant_id=participant_id, kind=kind, category=category, note=note,
                  severity=AlertSeverity(severity).value, source=AlertSource(source).value,
                  blocks_feedback=blocks_feedback)
    db.add(alert)
    db.flush()
    record_event(db, alert, AlertEventType.CREATED, to_status=alert.status, at=now, actor_role=actor_role)
    audit.record(db, "alert_created", participant_id, alert_id=str(alert.id), kind=kind, category=category,
                 severity=alert.severity, source=alert.source, blocks_feedback=blocks_feedback)
    alert_notifications.enqueue(db, NotificationKind.NEW, alert)      # email (outbox): μόνο η προτεραιότητα
    return alert


def open_alert(db: Session, participant_id: uuid.UUID, category: str) -> Optional[Alert]:
    """Το ανοιχτό (status ≠ closed) alert του κωδικού για την κατηγορία, αν υπάρχει (το πιο πρόσφατο)."""
    return db.scalar(select(Alert).where(Alert.participant_id == participant_id, Alert.category == category,
                                         Alert.status != AlertStatus.CLOSED.value)
                     .order_by(Alert.created_at.desc()).limit(1))


def record_repeat(db: Session, alert: Alert, now: Optional[datetime] = None) -> AlertEvent:
    """Νέο σήμα κινδύνου ενώ το alert είναι ανοιχτό: γεγονός repeat_signal με το συνολικό πλήθος σημάτων (το αρχικό
    + όλα τα repeat_signal), αντί για νέο alert."""
    previous = db.scalar(select(func.count()).select_from(AlertEvent).where(
        AlertEvent.alert_id == alert.id, AlertEvent.event == AlertEventType.REPEAT_SIGNAL.value)) or 0
    return record_event(db, alert, AlertEventType.REPEAT_SIGNAL, to_status=alert.status, at=now,
                        actor_role=ActorRole.SYSTEM.value, count=previous + 2)


def escalate(db: Session, alert: Alert, now: Optional[datetime] = None, staff_id: Optional[uuid.UUID] = None,
             actor_role: Optional[str] = None) -> Alert:
    """Άνθρωπος κάνει το alert να κρατά την ανατροφοδότηση (π.χ. medium που χρειάζεται παρέμβαση). Μία φορά."""
    if alert.blocks_feedback:
        return alert
    alert.blocks_feedback = True
    record_event(db, alert, AlertEventType.ESCALATED, to_status=alert.status, at=now, actor_role=actor_role)
    actor = {"staff_id": str(staff_id)} if staff_id is not None else {}
    audit.record(db, "alert_escalated", alert.participant_id, alert_id=str(alert.id), **actor)
    return alert


def set_status(db: Session, alert: Alert, status: str, note: Optional[str] = None,
               now: Optional[datetime] = None, staff_id: Optional[uuid.UUID] = None,
               actor_role: Optional[str] = None) -> Alert:
    """note=None: η σημείωση δεν αλλάζει. Γεγονότα: status_changed αν άλλαξε η κατάσταση, note_updated αν άλλαξε η
    σημείωση (και τα δύο αν άλλαξαν και τα δύο)."""
    previous = alert.status
    alert.status = status
    if status != previous:
        record_event(db, alert, AlertEventType.STATUS_CHANGED, from_status=previous, to_status=status, at=now,
                     actor_role=actor_role)
    if note is not None and note != alert.note:
        alert.note = note
        record_event(db, alert, AlertEventType.NOTE_UPDATED, to_status=status, at=now, actor_role=actor_role)
    actor = {"staff_id": str(staff_id)} if staff_id is not None else {}      # ποιος (λογοδοσία)· όχι στην κονσόλα
    audit.record(db, "alert_status_changed", alert.participant_id, alert_id=str(alert.id),
                 from_status=previous, to_status=status, **actor)    # η σημείωση δεν μπαίνει στο audit
    return alert


def events_of(db: Session, alert: Alert) -> list[AlertEvent]:
    return list(db.scalars(select(AlertEvent).where(AlertEvent.alert_id == alert.id).order_by(AlertEvent.id)))


# ---------------------------------------------------------------- αναγνωσμένο / μη αναγνωσμένο (ανά λογαριασμό κονσόλας)
# Δραστηριότητα που κάνει ένα alert ξανά «μη αναγνωσμένο»: δημιουργία, νέο σήμα, μήνυμα του παιδιού. Οι ενέργειες του
# προσωπικού (κατάσταση, σημείωση, κλιμάκωση) δεν το κάνουν.
ACTIVITY_EVENTS = (AlertEventType.CREATED.value, AlertEventType.REPEAT_SIGNAL.value, AlertEventType.HELP_MESSAGE.value)


def read_flags(db: Session, staff_id: uuid.UUID, alerts: list[Alert]) -> dict[uuid.UUID, bool]:
    ids = [a.id for a in alerts]
    if not ids:
        return {}
    last = dict(db.execute(select(AlertEvent.alert_id, func.max(AlertEvent.at)).where(
        AlertEvent.alert_id.in_(ids), AlertEvent.event.in_(ACTIVITY_EVENTS)).group_by(AlertEvent.alert_id)).all())
    reads = dict(db.execute(select(AlertRead.alert_id, AlertRead.read_at).where(
        AlertRead.staff_id == staff_id, AlertRead.alert_id.in_(ids))).all())
    return {a.id: a.id in reads and aware(reads[a.id]) >= aware(last.get(a.id) or a.created_at) for a in alerts}


def mark_read(db: Session, alert: Alert, staff_id: uuid.UUID, now: datetime) -> None:
    row = db.get(AlertRead, (alert.id, staff_id))
    if row is None:
        db.add(AlertRead(alert_id=alert.id, staff_id=staff_id, read_at=now))
    else:
        row.read_at = now


def mark_unread(db: Session, alert: Alert, staff_id: uuid.UUID) -> None:
    row = db.get(AlertRead, (alert.id, staff_id))
    if row is not None:
        db.delete(row)
