"""
app/db/models/alert_notification.py — outbox των email για τα alerts (Απόφαση 2026-12-13, docs/admin_console.md).

Μια γραμμή ανά email προς το ALERT_EMAIL_TO: είδος, κατάσταση, προσπάθειες, τελευταίο σφάλμα (μόνο τύπος και κωδικός
SMTP, ποτέ διευθύνσεις ή κείμενο), χρόνοι. Το περιεχόμενο του email ΔΕΝ αποθηκεύεται: φτιάχνεται τη στιγμή της
αποστολής από σταθερό κείμενο και την προτεραιότητα του alert (ή το πλήθος των ανοιχτών, στη σύνοψη). Χωρίς κωδικό
συμμετέχοντα και χωρίς κατηγορία. Γράφεται από το alert_service (new) και την εργασία app/jobs/alert_notifications.py
(reminder, daily_summary, αποστολή).
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow

from ..base import Base
from .enums import NotificationKind, NotificationStatus, check_in

MAX_ERROR_CHARS = 200


class AlertNotification(Base):
    __tablename__ = "alert_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("alerts.id"))   # null: daily_summary
    kind: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(8), default=NotificationStatus.PENDING.value)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[Optional[str]] = mapped_column(String(MAX_ERROR_CHARS))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(check_in("kind", NotificationKind), name="kind"),
        CheckConstraint(check_in("status", NotificationStatus), name="status"),
        Index("ix_alert_notifications_status", "status"),
        Index("ix_alert_notifications_alert_id_kind", "alert_id", "kind"),
    )
