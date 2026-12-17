"""
Email για τα alerts (outbox alert_notifications): υπενθυμίσεις, ημερήσια σύνοψη και αποστολή ό,τι εκκρεμεί.

    python -m app.jobs.alert_notifications           # από cron / systemd timer κάθε 5 λεπτά (docs/admin_console.md)

Κάθε εκτέλεση γράφεται στο job_runs (job=alert_notifications· failed αν απέτυχε κάποια αποστολή) και φαίνεται στο
/admin/system-status. Με ALERT_EMAIL_ENABLED=false τελειώνει αμέσως (γραμμή ok, 0 email). Βλ.
app/services/alert_notifications.py.
"""
import sys
from typing import Optional

from app.config import Settings
from app.core.clock import utcnow
from app.db.session import make_engine, make_sessionmaker
from app.services.alert_notifications import Sender, run_notification_job


def main(argv: Optional[list[str]] = None, settings: Optional[Settings] = None, sender: Optional[Sender] = None,
         clock=utcnow) -> int:
    settings = settings or Settings()
    engine = make_engine(settings.DATABASE_URL.get_secret_value())
    try:
        with make_sessionmaker(engine)() as db:
            r = run_notification_job(db, settings, sender, clock())
    finally:
        engine.dispose()
    print(f"enabled={settings.ALERT_EMAIL_ENABLED} sent={r.sent} failed={r.failed} gave_up={r.gave_up} "
          f"skipped={r.skipped} reminders={r.reminders} summaries={r.summaries}")
    return 1 if r.failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
