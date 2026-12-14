"""
app/services/help_messages.py — μήνυμα του παιδιού προς την ερευνητική ομάδα (Απόφαση 2026-12-14, σημείο 9).

Ροή: το /ask δίνει μήνυμα υποστήριξης (κατηγορία high) -> issue_token() δίνει help token (24 ώρες, μία αποστολή) ->
το παιδί βλέπει «Αν ντρέπεσαι να πάρεις τηλέφωνο… γράψε μας εδώ» -> POST /me/help-message με το token -> submit():
  - μόνο με RISK_AUTO_ALERTS_ENABLED=true (αλλιώς κανείς δεν παρακολουθεί: το πλαίσιο δεν εμφανίζεται καν)·
  - το token πρέπει να είναι του ίδιου παιδιού, να μην έχει λήξει, να μην έχει χρησιμοποιηθεί·
  - το πολύ HELP_MESSAGE_MAX_PER_DAY μηνύματα σε 24 ώρες·
  - συνδέεται με το ανοιχτό alert της κατηγορίας (ή ανοίγει νέο high), γεγονός help_message στο χρονολόγιο, email
    χωρίς κείμενο, audit χωρίς κείμενο (μόνο πλήθος χαρακτήρων).
Το κείμενο το διαβάζει μόνο το GET /admin/alerts/{id} (alert_messages()), με audit «help_messages_viewed».
"""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_pipeline.safety import risk_lexicon
from app.config import Settings
from app.core import audit
from app.core.security import InvalidToken, create_help_token, decode_help_token
from app.db.models import Alert, HelpMessage, Participant
from app.db.models.enums import (ActorRole, AlertEventType, AlertKind, AlertSeverity, AlertSource, NotificationKind)
from app.services import alert_notifications, alert_service

SENT_EVENT = "help_message_sent"


@dataclass
class HelpMessageError(Exception):
    status_code: int
    detail: str


def _high_categories(categories) -> list[str]:
    high = {c.id for c in risk_lexicon.default_risk_lexicon().categories if c.severity == AlertSeverity.HIGH.value}
    return [c for c in categories if c in high]


def issue_token(settings: Settings, participant_id: uuid.UUID, categories: list[str], now: datetime) -> Optional[str]:
    """Token μόνο για μήνυμα υποστήριξης με κατηγορία high και με ενεργά τα αυτόματα alerts· αλλιώς None."""
    high = _high_categories(categories)
    if not settings.RISK_AUTO_ALERTS_ENABLED or not high:
        return None
    token, _ = create_help_token(participant_id, high, settings.JWT_SECRET.get_secret_value(), now)
    return token


def submit(db: Session, settings: Settings, participant: Participant, token: str, text: str,
           now: datetime) -> HelpMessage:
    if not settings.RISK_AUTO_ALERTS_ENABLED:
        raise HelpMessageError(404, "not_available")
    try:
        pid, jti, categories, exp = decode_help_token(token, settings.JWT_SECRET.get_secret_value())
    except InvalidToken:
        raise HelpMessageError(403, "invalid_token") from None
    categories = _high_categories(categories)
    if pid != participant.id or not categories:
        raise HelpMessageError(403, "invalid_token")
    if exp <= int(now.timestamp()):
        raise HelpMessageError(410, "expired")
    if db.scalar(select(HelpMessage.id).where(HelpMessage.token_jti == jti)) is not None:
        raise HelpMessageError(409, "already_sent")
    sent = db.scalar(select(func.count()).select_from(HelpMessage).where(
        HelpMessage.participant_id == participant.id, HelpMessage.created_at >= now - timedelta(hours=24))) or 0
    if sent >= settings.HELP_MESSAGE_MAX_PER_DAY:
        raise HelpMessageError(429, "help_limit")
    text = text.strip()
    if not text:
        raise HelpMessageError(422, "text_required")

    alert = next((a for a in (alert_service.open_alert(db, participant.id, c) for c in categories) if a), None)
    if alert is None:
        alert = alert_service.create_alert(db, participant.id, AlertKind.SAFETY.value, categories[0], now=now,
                                           severity=AlertSeverity.HIGH.value, source=AlertSource.AUTO.value,
                                           blocks_feedback=True, actor_role=ActorRole.SYSTEM.value)
    message = HelpMessage(participant_id=participant.id, alert_id=alert.id, token_jti=jti, text=text, created_at=now)
    db.add(message)
    alert_service.record_event(db, alert, AlertEventType.HELP_MESSAGE, to_status=alert.status, at=now,
                               actor_role=ActorRole.SYSTEM.value)
    alert_notifications.enqueue(db, NotificationKind.HELP_MESSAGE, alert, now)
    audit.record(db, SENT_EVENT, participant.id, alert_id=str(alert.id), chars=len(text))
    db.commit()
    return message


def counts(db: Session, alert_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Πλήθος μηνυμάτων ανά alert (για τη λίστα της κονσόλας: μόνο αριθμός, ποτέ κείμενο)."""
    if not alert_ids:
        return {}
    return dict(db.execute(select(HelpMessage.alert_id, func.count()).where(HelpMessage.alert_id.in_(alert_ids))
                           .group_by(HelpMessage.alert_id)).all())


def alert_messages(db: Session, alert: Alert) -> list[HelpMessage]:
    return list(db.scalars(select(HelpMessage).where(HelpMessage.alert_id == alert.id)
                           .order_by(HelpMessage.created_at, HelpMessage.id)))
