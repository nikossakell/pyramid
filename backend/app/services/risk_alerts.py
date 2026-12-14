"""
app/services/risk_alerts.py — αυτόματα alerts κινδύνου από το κείμενο του παιδιού (Απόφαση 2026-12-13, σημεία 1-3).

Ο ίδιος έλεγχος (ai_pipeline/safety/risk_lexicon.py, data/risk_lexicon.json) για το /ask και το /meals/text. ΜΟΝΟ με
RISK_AUTO_ALERTS_ENABLED=true· αλλιώς δεν γίνεται τίποτα (ούτε μέτρηση). Ό,τι βλέπει το παιδί δεν αλλάζει.

Για κάθε κατηγορία με προτεραιότητα που ταίριαξε:
  1. audit «risk_signal» με κωδικό, κατηγορία, προτεραιότητα και πηγή (ask | meal_text) — ΠΟΤΕ κείμενο, απόσπασμα ή
     λέξη. Το διαβάζει μόνο αυτό το module (μέτρηση medium· core/audit.py, INTERNAL_READERS).
  2. ανοιχτό alert για τον ίδιο κωδικό + κατηγορία -> γεγονός repeat_signal (count) στο alert, όχι νέο alert·
  3. high -> νέο alert με την πρώτη εμφάνιση (kind=safety, blocks_feedback: κρατά την ανατροφοδότηση)·
  4. medium -> νέο alert όταν τα σήματα της κατηγορίας στις τελευταίες RISK_MEDIUM_WINDOW_DAYS ημέρες φτάσουν τα
     RISK_MEDIUM_THRESHOLD ([*παιδίατρος]), με blocks_feedback=false (μέχρι να το κλιμακώσει άνθρωπος).
Το commit το κάνει ο καλών, στην ίδια συναλλαγή με το audit του αιτήματος.
"""
import uuid
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_pipeline.safety import risk_lexicon
from app.config import Settings
from app.core import audit
from app.db.models import AuditLog
from app.db.models.enums import ActorRole, AlertKind, AlertSeverity, AlertSource
from app.services import alert_service

SIGNAL_EVENT = "risk_signal"
Source = Literal["ask", "meal_text"]


def _signals_in_window(db: Session, participant_id: uuid.UUID, category: str, since: datetime) -> int:
    return db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.participant_id == participant_id, AuditLog.event == SIGNAL_EVENT, AuditLog.ts >= since,
        AuditLog.payload["category"].as_string() == category)) or 0


def check_text(db: Session, settings: Settings, participant_id: uuid.UUID, text: str, source: Source,
               now: datetime) -> list[str]:
    """Οι κατηγορίες για τις οποίες άνοιξε νέο alert (για τα tests· κανείς δεν το επιστρέφει στο παιδί)."""
    if not settings.RISK_AUTO_ALERTS_ENABLED:
        return []
    opened: list[str] = []
    for category, severity in risk_lexicon.classify(text).hits:
        audit.record(db, SIGNAL_EVENT, participant_id, category=category, severity=severity, source=source)
        db.flush()
        alert = alert_service.open_alert(db, participant_id, category)
        if alert is not None:
            alert_service.record_repeat(db, alert, now)
            continue
        if severity == AlertSeverity.MEDIUM.value:
            since = now - timedelta(days=settings.RISK_MEDIUM_WINDOW_DAYS)
            if _signals_in_window(db, participant_id, category, since) < settings.RISK_MEDIUM_THRESHOLD:
                continue
        alert_service.create_alert(db, participant_id, AlertKind.SAFETY.value, category, now=now, severity=severity,
                                   source=AlertSource.AUTO.value,
                                   blocks_feedback=severity == AlertSeverity.HIGH.value,
                                   actor_role=ActorRole.SYSTEM.value)
        opened.append(category)
    return opened
