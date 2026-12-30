"""
Νυχτερινή κατανομή πακέτων καρτών (ένα ανά παιδί και ημέρα, συχνά άδειο) (π.χ. 03:00, από cron/systemd timer ή `docker compose exec backend ...`).

    python -m app.jobs.daily_card_drops                    # για χθες (στη ζώνη APP_TIMEZONE)
    python -m app.jobs.daily_card_drops --date 2026-11-09  # για συγκεκριμένη ημέρα

Μόνο ενεργοί συμμετέχοντες της ομάδας παρέμβασης που ήταν ακόμα στη μελέτη την ημέρα-στόχο (STUDY_DURATION_DAYS).
Idempotent: δεύτερη εκτέλεση για την ίδια ημέρα δεν δίνει δεύτερο πακέτο. Με COMPLETE_DAY_MODE=auto σημειώνει πρώτα
πλήρη την ημέρα όσων έχουν ≥ AUTO_COMPLETE_MIN_MEALS γεύματα (τυπώνει και auto_completed=).
Κάθε εκτέλεση γράφεται στον πίνακα job_runs (αρχή, τέλος, ok / failed, πλήθος καρτών) για το /admin/system-status.
Βλ. app/services/card_service.py και rule_engine/card_rules.py.
"""
import argparse
import sys
from datetime import date, timedelta
from typing import Optional

from app.config import Settings
from app.core.clock import local_today, utcnow
from app.db.session import make_engine, make_sessionmaker
from app.services.card_service import run_card_job
from app.services.food_catalog import FoodsUnavailable, build_catalog, reference_files


def main(argv: Optional[list[str]] = None, settings: Optional[Settings] = None) -> int:
    settings = settings or Settings()
    p = argparse.ArgumentParser(description="Κάρτες της ημέρας (προεπιλογή: χθες).")
    p.add_argument("--date", type=date.fromisoformat, default=None, help="YYYY-MM-DD")
    args = p.parse_args(argv)
    day = args.date or local_today(settings.tz, utcnow()) - timedelta(days=1)
    engine = make_engine(settings.DATABASE_URL.get_secret_value())
    try:
        with make_sessionmaker(engine)() as db:
            try:
                catalog = build_catalog(db, reference_files(settings))
            except FoodsUnavailable:
                print("foods_unavailable: the food tables are empty (run make seed)")
                return 1
            summary = run_card_job(db, catalog, day, settings)
    finally:
        engine.dispose()
    line = f"day={summary['day']} participants={summary['participants']} new_packs={summary['new_packs']} new_cards={summary['new_cards']}"
    if settings.COMPLETE_DAY_MODE == "auto":
        line += f" auto_completed={summary['auto_completed']}"
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
