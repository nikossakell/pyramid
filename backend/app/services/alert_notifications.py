"""
app/services/alert_notifications.py — email για τα alerts μέσω outbox (πίνακας alert_notifications).

  - new: μπαίνει στο outbox μαζί με το alert (alert_service.create_alert), στην ίδια συναλλαγή·
  - reminder: η εργασία το προσθέτει όσο ένα alert μένει «new» για ALERT_REMIND_HOURS ([*SOP]), ξανά κάθε τόσες ώρες·
  - daily_summary: μία φορά την ημέρα (APP_TIMEZONE), από τις ALERT_SUMMARY_HOUR, μόνο αν υπάρχουν ανοιχτά alerts.
Η εργασία (python -m app.jobs.alert_notifications, cron / systemd timer κάθε 5 λεπτά) στέλνει ό,τι είναι pending·
αποτυχία -> νέα προσπάθεια στην επόμενη εκτέλεση, failed μετά από ALERT_EMAIL_MAX_ATTEMPTS· κάθε εκτέλεση γράφεται
στο job_runs (failed αν απέτυχε κάποια αποστολή). Με ALERT_EMAIL_ENABLED=false δεν στέλνει και δεν προσθέτει
υπενθυμίσεις ή σύνοψη· τα «new» μένουν pending και, αν ενεργοποιηθεί αργότερα, στέλνονται μόνο για alerts που είναι
ακόμα ανοιχτά (τα υπόλοιπα γίνονται skipped).

Περιεχόμενο: σταθερό και ελάχιστο [*προς έγκριση]· μόνο η προτεραιότητα (high | medium) ή το πλήθος των ανοιχτών.
ΠΟΤΕ κωδικός συμμετέχοντα, κατηγορία ή σύνδεσμος με ids. SMTP μόνο με STARTTLS (αλλιώς αποτυχία, όχι απλό κείμενο).
"""
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Optional, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.clock import aware, local_today
from app.db.models import Alert, AlertNotification, JobRun
from app.db.models.alert_notification import MAX_ERROR_CHARS
from app.db.models.enums import AlertStatus, JobStatus, NotificationKind, NotificationStatus

JOB = "alert_notifications"

# [*προς έγκριση] Σταθερά κείμενα· μόνο {severity} (high | medium) ή {count}.
SUBJECT_NEW = "PYRAMID: νέα ειδοποίηση"
BODY_NEW = "Υπάρχει νέα ειδοποίηση προτεραιότητας {severity}. Συνδεθείτε στην κονσόλα."
SUBJECT_REMINDER = "PYRAMID: υπενθύμιση ειδοποίησης"
BODY_REMINDER = "Μια ειδοποίηση προτεραιότητας {severity} περιμένει ακόμα. Συνδεθείτε στην κονσόλα."
SUBJECT_SUMMARY = "PYRAMID: ανοιχτές ειδοποιήσεις"
BODY_SUMMARY = "Ανοιχτές ειδοποιήσεις: {count}. Συνδεθείτε στην κονσόλα."
SUBJECT_HELP = "PYRAMID: μήνυμα συμμετέχοντα"          # [*προς έγκριση] χωρίς το κείμενο του παιδιού
BODY_HELP = ("Ένας συμμετέχων έγραψε μήνυμα στην ομάδα (ειδοποίηση προτεραιότητας {severity}). "
             "Συνδεθείτε στην κονσόλα το συντομότερο.")


class Sender(Protocol):
    def send(self, subject: str, body: str) -> None: ...


class StartTlsRequired(RuntimeError):
    pass


class SmtpSender:
    """smtplib με υποχρεωτικό STARTTLS (πιστοποιητικό και hostname ελέγχονται). Ένα email σε όλο το ALERT_EMAIL_TO."""

    def __init__(self, settings: Settings, smtp_class=smtplib.SMTP, context: Optional[ssl.SSLContext] = None):
        self.settings, self.smtp_class = settings, smtp_class
        self.context = context or ssl.create_default_context()

    def send(self, subject: str, body: str) -> None:
        s = self.settings
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = s.SMTP_FROM, ", ".join(s.alert_email_to), subject
        msg.set_content(body)
        with self.smtp_class(s.SMTP_HOST, s.SMTP_PORT, timeout=s.SMTP_TIMEOUT_SECONDS) as smtp:
            smtp.ehlo()
            if not smtp.has_extn("starttls"):
                raise StartTlsRequired("server does not offer STARTTLS")
            smtp.starttls(context=self.context)
            smtp.ehlo()
            if s.SMTP_USER:
                smtp.login(s.SMTP_USER, s.SMTP_PASSWORD.get_secret_value() if s.SMTP_PASSWORD else "")
            smtp.send_message(msg)


def enqueue(db: Session, kind: NotificationKind, alert: Optional[Alert] = None,
            now: Optional[datetime] = None) -> AlertNotification:
    row = AlertNotification(alert_id=alert.id if alert is not None else None, kind=kind.value,
                            status=NotificationStatus.PENDING.value, attempts=0,
                            **({"created_at": now} if now is not None else {}))
    db.add(row)
    return row


def compose(db: Session, row: AlertNotification) -> Optional[tuple[str, str]]:
    """(θέμα, κείμενο) ή None αν δεν έχει πια νόημα (το alert έκλεισε, ή για υπενθύμιση: δεν είναι πια «new»)."""
    if row.kind == NotificationKind.DAILY_SUMMARY.value:
        return SUBJECT_SUMMARY, BODY_SUMMARY.format(count=open_alerts(db))
    alert = db.get(Alert, row.alert_id)
    if alert is None or alert.status == AlertStatus.CLOSED.value:
        return None
    if row.kind == NotificationKind.REMINDER.value:
        if alert.status != AlertStatus.NEW.value:
            return None
        return SUBJECT_REMINDER, BODY_REMINDER.format(severity=alert.severity)
    if row.kind == NotificationKind.HELP_MESSAGE.value:
        return SUBJECT_HELP, BODY_HELP.format(severity=alert.severity)
    return SUBJECT_NEW, BODY_NEW.format(severity=alert.severity)


def open_alerts(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Alert).where(Alert.status != AlertStatus.CLOSED.value)) or 0


def _error(e: Exception) -> str:
    """Μόνο τύπος και κωδικός SMTP: ποτέ το μήνυμα του server (μπορεί να έχει διευθύνσεις)."""
    code = getattr(e, "smtp_code", None)
    return (type(e).__name__ + (f" {code}" if code is not None else ""))[:MAX_ERROR_CHARS]


def enqueue_due(db: Session, settings: Settings, now: datetime) -> dict:
    """Υπενθυμίσεις και ημερήσια σύνοψη που οφείλονται τώρα."""
    reminders = 0
    cutoff = now - timedelta(hours=settings.ALERT_REMIND_HOURS)
    for alert in db.scalars(select(Alert).where(Alert.status == AlertStatus.NEW.value)):
        if aware(alert.created_at) > cutoff:
            continue
        last = db.scalar(select(func.max(AlertNotification.created_at)).where(
            AlertNotification.alert_id == alert.id,
            AlertNotification.kind.in_([NotificationKind.NEW.value, NotificationKind.REMINDER.value])))
        if last is not None and aware(last) > cutoff:
            continue
        enqueue(db, NotificationKind.REMINDER, alert, now)
        reminders += 1

    summary = 0
    today = local_today(settings.tz, now)
    if now.astimezone(settings.tz).hour >= settings.ALERT_SUMMARY_HOUR and open_alerts(db) > 0:
        day_start = datetime.combine(today, datetime.min.time(), tzinfo=settings.tz).astimezone(timezone.utc)
        exists = db.scalar(select(AlertNotification.id).where(
            AlertNotification.kind == NotificationKind.DAILY_SUMMARY.value,
            AlertNotification.created_at >= day_start).limit(1))
        if exists is None:
            enqueue(db, NotificationKind.DAILY_SUMMARY, None, now)
            summary = 1
    db.flush()
    return {"reminders": reminders, "summaries": summary}


@dataclass
class JobResult:
    sent: int = 0
    failed: int = 0
    skipped: int = 0
    reminders: int = 0
    summaries: int = 0
    gave_up: int = 0


def send_pending(db: Session, settings: Settings, sender: Sender, now: datetime, result: JobResult) -> None:
    for row in list(db.scalars(select(AlertNotification).where(
            AlertNotification.status == NotificationStatus.PENDING.value).order_by(AlertNotification.id))):
        content = compose(db, row)
        if content is None:
            row.status = NotificationStatus.SKIPPED.value
            result.skipped += 1
            db.commit()
            continue
        try:
            sender.send(*content)
        except Exception as e:                     # κάθε αποτυχία: νέα προσπάθεια στην επόμενη εκτέλεση
            row.attempts += 1
            row.last_error = _error(e)
            result.failed += 1
            if row.attempts >= settings.ALERT_EMAIL_MAX_ATTEMPTS:
                row.status = NotificationStatus.FAILED.value
                result.gave_up += 1
        else:
            row.attempts += 1
            row.status, row.sent_at, row.last_error = NotificationStatus.SENT.value, now, None
            result.sent += 1
        db.commit()


def run_notification_job(db: Session, settings: Settings, sender: Optional[Sender], now: datetime) -> JobResult:
    """Μία εκτέλεση της εργασίας, με γραμμή στο job_runs (running -> ok / failed)."""
    result = JobResult()
    run = JobRun(job=JOB, day=local_today(settings.tz, now), started_at=now)
    db.add(run)
    db.commit()
    run_id = run.id
    try:
        if settings.ALERT_EMAIL_ENABLED:
            due = enqueue_due(db, settings, now)
            result.reminders, result.summaries = due["reminders"], due["summaries"]
            db.commit()
            send_pending(db, settings, sender or SmtpSender(settings), now, result)
    except Exception:
        db.rollback()
        run = db.get(JobRun, run_id)
        run.status, run.finished_at = JobStatus.FAILED.value, now
        db.commit()
        raise
    run = db.get(JobRun, run_id)
    run.status = JobStatus.FAILED.value if result.failed else JobStatus.OK.value
    run.finished_at, run.count = now, result.sent
    db.commit()
    return result


def outbox_problems(db: Session) -> dict:
    """Για το /admin/system-status: εκκρεμή και αποτυχημένα email (χωρίς περιεχόμενο)."""
    counts = dict(db.execute(select(AlertNotification.status, func.count()).group_by(AlertNotification.status)).all())
    return {"pending": counts.get(NotificationStatus.PENDING.value, 0),
            "failed": counts.get(NotificationStatus.FAILED.value, 0),
            "retrying": db.scalar(select(func.count()).select_from(AlertNotification).where(
                AlertNotification.status == NotificationStatus.PENDING.value, AlertNotification.attempts > 0)) or 0}
