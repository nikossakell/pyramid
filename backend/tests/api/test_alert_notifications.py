"""Email για τα alerts (Απόφαση 2026-12-13, docs/admin_console.md): outbox, εργασία με επαναλήψεις, STARTTLS, σταθερό
κείμενο χωρίς κωδικό και κατηγορία. Ψεύτικος SMTP server (FakeSMTP): κανένα δίκτυο."""
import smtplib
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.core.clock import utcnow
from app.db.models import Alert, AlertNotification, JobRun
from app.jobs import alert_notifications as job_module
from app.services import alert_service
from app.services.alert_notifications import (BODY_NEW, SUBJECT_NEW, SmtpSender, StartTlsRequired,
                                              run_notification_job)

from .conftest import add_participant, build_app, make_settings

EMAIL = {"ALERT_EMAIL_ENABLED": True, "ALERT_EMAIL_TO": "oncall@example.org, pi@example.org",
         "SMTP_HOST": "smtp.example.org", "SMTP_FROM": "pyramid@example.org"}


class FakeSMTP:
    """Ίδιο API με το smtplib.SMTP όσο το χρειάζεται ο SmtpSender. Καταγράφει ό,τι θα έστελνε."""
    sent: list = []
    calls: list = []
    starttls_offered = True
    fail_with = None

    def __init__(self, host, port, timeout=None):
        FakeSMTP.calls.append(("connect", host, port, timeout))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def ehlo(self):
        FakeSMTP.calls.append(("ehlo",))

    def has_extn(self, name):
        return name == "starttls" and FakeSMTP.starttls_offered

    def starttls(self, context=None):
        FakeSMTP.calls.append(("starttls", context is not None))

    def login(self, user, password):
        FakeSMTP.calls.append(("login", user))

    def send_message(self, msg):
        if FakeSMTP.fail_with is not None:
            raise FakeSMTP.fail_with
        FakeSMTP.sent.append(msg)


def _at_local_hour(hour: int) -> datetime:
    from zoneinfo import ZoneInfo
    local = utcnow().astimezone(ZoneInfo("Europe/Athens")).replace(hour=hour, minute=30, second=0, microsecond=0)
    return local.astimezone(timezone.utc)


BASE = _at_local_hour(7)          # πριν από τη σύνοψη των 08:00· ανεξάρτητο από την ώρα που τρέχουν τα tests
NO_SUMMARY = {"ALERT_SUMMARY_HOUR": 23}


@pytest.fixture(autouse=True)
def fake_smtp():
    FakeSMTP.sent, FakeSMTP.calls, FakeSMTP.starttls_offered, FakeSMTP.fail_with = [], [], True, None
    yield FakeSMTP


@pytest.fixture
def mail_app():
    app = build_app(**EMAIL)
    yield app
    app.state.engine.dispose()


def run(app, now=None, settings=None):
    s = settings or app.state.settings
    with app.state.sessionmaker() as db:
        return run_notification_job(db, s, SmtpSender(s, smtp_class=FakeSMTP), now or BASE)


def new_alert(app, severity="high", category="self_harm", created_at=BASE):
    p, _ = add_participant(app)
    with app.state.sessionmaker() as db:
        a = alert_service.create_alert(db, p.id, "safety", category, severity=severity)
        if created_at is not None:
            a.created_at = created_at
            db.flush()
            for n in db.query(AlertNotification).filter_by(alert_id=a.id):
                n.created_at = created_at
        db.commit()
        return p.id, a.id


def outbox(app):
    with app.state.sessionmaker() as db:
        return [(n.kind, n.status, n.attempts, n.last_error) for n in db.query(AlertNotification).order_by(
            AlertNotification.id)]


def jobs(app):
    with app.state.sessionmaker() as db:
        return [(j.job, j.status, j.count) for j in db.query(JobRun).order_by(JobRun.id)]


# ---------- περιεχόμενο ----------

@pytest.mark.parametrize("severity", ["high", "medium"])
def test_new_alert_sends_one_fixed_minimal_email(mail_app, severity):
    pid, aid = new_alert(mail_app, severity=severity, category="purging")
    assert outbox(mail_app) == [("new", "pending", 0, None)]
    r = run(mail_app)
    assert (r.sent, r.failed) == (1, 0)
    [msg] = FakeSMTP.sent
    assert msg["Subject"] == SUBJECT_NEW == "PYRAMID: νέα ειδοποίηση"
    body = msg.get_content().strip()
    assert body == BODY_NEW.format(severity=severity)
    assert body == f"Υπάρχει νέα ειδοποίηση προτεραιότητας {severity}. Συνδεθείτε στην κονσόλα."
    whole = msg.as_string() + body
    for leak in (str(pid), pid.hex, str(pid)[:8], str(aid), aid.hex, str(aid)[:8], "purging", "http", "/admin"):
        assert leak not in whole, leak
    assert msg["To"] == "oncall@example.org, pi@example.org" and msg["From"] == "pyramid@example.org"
    assert outbox(mail_app) == [("new", "sent", 1, None)]
    assert jobs(mail_app) == [("alert_notifications", "ok", 1)]


def test_starttls_is_required(mail_app):
    new_alert(mail_app)
    FakeSMTP.starttls_offered = False
    r = run(mail_app)
    assert (r.sent, r.failed) == (0, 1) and FakeSMTP.sent == []
    assert outbox(mail_app) == [("new", "pending", 1, "StartTlsRequired")]
    assert ("starttls", True) not in FakeSMTP.calls


def test_starttls_before_login(mail_app):
    settings = mail_app.state.settings.model_copy(update={"SMTP_USER": "pyramid", "SMTP_PASSWORD": None})
    new_alert(mail_app)
    run(mail_app, settings=settings)
    names = [c[0] for c in FakeSMTP.calls]
    assert names.index("starttls") < names.index("login") and ("connect", "smtp.example.org", 587, 20.0) in FakeSMTP.calls


def test_real_smtp_sender_refuses_a_server_without_starttls():
    with pytest.raises(StartTlsRequired):
        FakeSMTP.starttls_offered = False
        SmtpSender(make_settings(**EMAIL), smtp_class=FakeSMTP).send("s", "b")


# ---------- αποτυχίες και επαναλήψεις ----------

def test_failures_are_retried_then_marked_failed_and_logged_in_job_runs(mail_app):
    new_alert(mail_app)
    FakeSMTP.fail_with = smtplib.SMTPResponseException(451, b"mailbox oncall@example.org busy")
    for n in range(1, 5):
        assert run(mail_app).failed == 1
        assert outbox(mail_app) == [("new", "pending", n, "SMTPResponseException 451")]
    assert run(mail_app).gave_up == 1
    assert outbox(mail_app) == [("new", "failed", 5, "SMTPResponseException 451")]
    assert [j[1] for j in jobs(mail_app)] == ["failed"] * 5
    assert run(mail_app).failed == 0 and jobs(mail_app)[-1] == ("alert_notifications", "ok", 0)   # δεν ξαναδοκιμάζει


def test_recovered_email_is_sent_on_the_next_run(mail_app):
    new_alert(mail_app)
    FakeSMTP.fail_with = OSError("connection refused")
    run(mail_app)
    FakeSMTP.fail_with = None
    assert run(mail_app).sent == 1 and outbox(mail_app) == [("new", "sent", 2, None)]


# ---------- disabled, closed ----------

def test_disabled_sends_nothing(app):
    new_alert(app)
    with app.state.sessionmaker() as db:
        r = run_notification_job(db, app.state.settings, SmtpSender(app.state.settings, smtp_class=FakeSMTP), utcnow())
    assert (r.sent, FakeSMTP.sent) == (0, []) and outbox(app) == [("new", "pending", 0, None)]
    assert jobs(app) == [("alert_notifications", "ok", 0)]


def test_alert_closed_before_sending_is_skipped(mail_app):
    _, aid = new_alert(mail_app)
    with mail_app.state.sessionmaker() as db:
        alert_service.set_status(db, db.get(Alert, aid), "closed")
        db.commit()
    assert run(mail_app).skipped == 1 and FakeSMTP.sent == []
    assert outbox(mail_app) == [("new", "skipped", 0, None)]


# ---------- υπενθύμιση και σύνοψη ----------

def test_reminder_when_still_new_after_the_remind_hours(mail_app):
    settings = mail_app.state.settings.model_copy(update=NO_SUMMARY)
    now = BASE
    _, aid = new_alert(mail_app, created_at=now - timedelta(hours=3))
    run(mail_app, now, settings)                                       # στέλνει το new· νωρίς για υπενθύμιση
    assert [k for k, *_ in outbox(mail_app)] == ["new"]
    later = now + timedelta(hours=1, minutes=1)                        # 4 ώρες και 1 λεπτό από τη δημιουργία
    r = run(mail_app, later, settings)
    assert (r.reminders, r.sent) == (1, 1)
    assert FakeSMTP.sent[-1]["Subject"] == "PYRAMID: υπενθύμιση ειδοποίησης"
    assert FakeSMTP.sent[-1].get_content().strip() == ("Μια ειδοποίηση προτεραιότητας high περιμένει ακόμα. "
                                                       "Συνδεθείτε στην κονσόλα.")
    assert run(mail_app, later + timedelta(minutes=5), settings).reminders == 0    # όχι ξανά μέσα στις 4 ώρες
    assert run(mail_app, later + timedelta(hours=4, minutes=1), settings).reminders == 1   # ξανά μετά από 4 ώρες
    with mail_app.state.sessionmaker() as db:
        alert_service.set_status(db, db.get(Alert, aid), "in_progress")
        db.commit()
    assert run(mail_app, later + timedelta(hours=9), settings).reminders == 0      # ανέλαβε κάποιος: τέλος


def test_reminder_hours_follow_the_setting(mail_app):
    settings = mail_app.state.settings.model_copy(update={"ALERT_REMIND_HOURS": 1, **NO_SUMMARY})
    new_alert(mail_app, created_at=BASE - timedelta(minutes=61))
    assert run(mail_app, BASE, settings=settings).reminders == 1


def test_daily_summary_once_a_day_after_the_hour_with_open_alerts_only(mail_app):
    morning, early = _at_local_hour(9), _at_local_hour(7)
    assert run(mail_app, morning).summaries == 0                       # κανένα ανοιχτό alert
    new_alert(mail_app)
    new_alert(mail_app, severity="medium")
    assert run(mail_app, early).summaries == 0                         # πριν τις 08:00
    r = run(mail_app, morning)
    assert r.summaries == 1
    summary = [m for m in FakeSMTP.sent if m["Subject"] == "PYRAMID: ανοιχτές ειδοποιήσεις"]
    assert [m.get_content().strip() for m in summary] == ["Ανοιχτές ειδοποιήσεις: 2. Συνδεθείτε στην κονσόλα."]
    assert run(mail_app, morning + timedelta(hours=3)).summaries == 0  # μία φορά την ημέρα


# ---------- ρυθμίσεις και εργασία ----------

@pytest.mark.parametrize("missing", ["ALERT_EMAIL_TO", "SMTP_HOST", "SMTP_FROM"])
def test_enabled_email_needs_recipients_host_and_sender(missing):
    with pytest.raises(ValidationError, match=missing):
        make_settings(**{**EMAIL, missing: ""})


def test_job_module_runs_once_and_reports(tmp_path, capsys):
    from alembic import command

    from .test_cli_alembic import alembic_config
    url = f"sqlite:///{tmp_path / 'jobs.db'}"
    command.upgrade(alembic_config(url), "head")
    app = build_app(seed_foods=False, DATABASE_URL=url, **EMAIL)
    new_alert(app)
    settings = app.state.settings
    rc = job_module.main([], settings=settings, sender=SmtpSender(settings, smtp_class=FakeSMTP), clock=lambda: BASE)
    assert rc == 0 and "sent=1" in capsys.readouterr().out
    FakeSMTP.fail_with = OSError("down")
    new_alert(app)
    assert job_module.main([], settings=settings, sender=SmtpSender(settings, smtp_class=FakeSMTP),
                           clock=lambda: BASE) == 1
    app.state.engine.dispose()


def test_outbox_rows_hold_no_participant_or_content(mail_app):
    pid, _ = new_alert(mail_app, category="self_harm")
    run(mail_app)
    with mail_app.state.sessionmaker() as db:
        row = db.query(AlertNotification).one()
        values = " ".join(str(getattr(row, c.name)) for c in AlertNotification.__table__.columns)
    assert str(pid) not in values and pid.hex not in values and "self_harm" not in values
    assert {c.name for c in AlertNotification.__table__.columns} == {
        "id", "alert_id", "kind", "status", "attempts", "last_error", "created_at", "sent_at"}


def test_uuid_helper_sanity():
    assert uuid.UUID(int=0).hex == "0" * 32
