"""
ΜΟΝΟ ανάπτυξη: πλήρεις ημέρες με demo γεύματα για έναν υπάρχοντα συμμετέχοντα, ώστε η αρχική να έχει ανατροφοδότηση
(ο rule engine θέλει ≥ 3 πλήρεις ημέρες στις τελευταίες EVALUATION_WINDOW_DAYS) και να δοκιμάζεται το Krikri.

    python scripts/dev_demo_days.py --key 755W-V5WC-PYWB            # 3 ημέρες: σήμερα και οι 2 προηγούμενες
    python scripts/dev_demo_days.py --key 755W-V5WC-PYWB --days 4

Γράφει μέσα από τις ίδιες υπηρεσίες με την εφαρμογή (meal_service.confirm_meal / complete_day: ίδιοι έλεγχοι,
γραμμάρια από τις μερίδες του πίνακα, ίδιο audit) και ένα audit "dev_demo_data". Idempotent: σταθερό client_meal_id
ανά (συμμετέχων, ημέρα, γεύμα), άρα δεύτερη εκτέλεση δεν διπλασιάζει τίποτα. Δεν ξεκινά πριν από το enrollment_date.
Αρνείται να τρέξει εκτός ENVIRONMENT=development.
"""
import argparse
import sys
import uuid
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from app.config import Settings  # noqa: E402
from app.core import audit  # noqa: E402
from app.core.clock import local_today, utcnow  # noqa: E402
from app.core.security import key_hmac, normalize_access_key  # noqa: E402
from app.db.models import Participant  # noqa: E402
from app.db.session import make_engine, make_sessionmaker  # noqa: E402
from app.services import meal_service  # noqa: E402
from app.services.food_catalog import CatalogStore, reference_files  # noqa: E402

NAMESPACE = uuid.UUID("6f1c2b3a-9d4e-4c1f-8a7b-0d2e5f6a7b8c")   # σταθερό: idempotent client_meal_id

# Τυπικές μέρες ενός παιδιού 10-16 στην Ελλάδα, με λίγα «λιγότερο καλά» (αναψυκτικό, πατατάκια, μπισκότα), ώστε ο
# rule engine να έχει τι να πει. (γεύμα, πηγή, [(food_id, μερίδα)]). Όλα τα food_id υπάρχουν στον πίνακα (make seed).
DEMO_DAYS: list[list[tuple[str, str, list[tuple[str, str]]]]] = [
    [
        ("breakfast", "manual", [("milk_semi", "medium"), ("cornflakes", "medium"), ("banana", "small")]),
        ("morning_snack", "manual", [("bread_white", "small"), ("ham", "small"), ("gouda", "small")]),
        ("lunch", "text", [("pastitsio", "medium"), ("greek_salad", "small")]),
        ("afternoon_snack", "manual", [("choc_chip_cookies", "small"), ("orange_juice", "medium")]),
        ("dinner", "text", [("chicken_breast", "medium"), ("rice_white", "medium"), ("yogurt", "small")]),
    ],
    [
        ("breakfast", "manual", [("chocolate_milk", "medium"), ("croissant", "medium")]),
        ("morning_snack", "manual", [("bread_roll", "medium"), ("graviera", "small")]),
        ("lunch", "text", [("lentil_soup", "medium"), ("bread_village", "small"), ("feta", "small")]),
        ("afternoon_snack", "manual", [("apple", "medium")]),
        ("dinner", "text", [("pizza", "medium"), ("cola", "medium")]),
    ],
    [
        ("breakfast", "manual", [("greek_yogurt", "medium"), ("honey", "small"), ("walnuts", "small")]),
        ("morning_snack", "manual", [("crisps", "small")]),
        ("lunch", "text", [("spaghetti_bolognese", "large"), ("parmesan", "small")]),
        ("afternoon_snack", "manual", [("mandarin", "medium"), ("butter_cookies", "small")]),
        ("dinner", "text", [("fish_fingers", "medium"), ("potato_mashed", "medium"), ("carrot_raw", "small")]),
    ],
    [
        ("breakfast", "manual", [("bread_wholewheat", "medium"), ("peanut_butter", "small"), ("milk_semi", "medium")]),
        ("lunch", "text", [("green_beans", "medium"), ("potato_boiled", "small"), ("feta", "small"), ("bread_village", "small")]),
        ("afternoon_snack", "manual", [("strawberries", "medium")]),
        ("dinner", "text", [("keftedes", "medium"), ("french_fries", "medium"), ("tomato", "small")]),
    ],
]

SLOT_HOUR = {"breakfast": 8, "morning_snack": 11, "lunch": 14, "afternoon_snack": 17, "dinner": 20, "snack": 21}


def parse_args(argv: Optional[list[str]]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ΜΟΝΟ ανάπτυξη: πλήρεις ημέρες με demo γεύματα για έναν συμμετέχοντα.")
    p.add_argument("--key", required=True, help="κλειδί πρόσβασης του συμμετέχοντα (π.χ. 755W-V5WC-PYWB)")
    p.add_argument("--days", type=int, default=3, choices=range(1, len(DEMO_DAYS) + 1),
                   help="πόσες ημέρες, με τελευταία τη σημερινή (προεπιλογή 3)")
    return p.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    settings = Settings()
    if settings.ENVIRONMENT != "development":
        print("Αρνούμαι: μόνο με ENVIRONMENT=development (demo δεδομένα).", file=sys.stderr)
        return 2
    key = normalize_access_key(args.key)
    if key is None:
        print("Μη έγκυρο κλειδί.", file=sys.stderr)
        return 2

    sessions = make_sessionmaker(make_engine(settings.DATABASE_URL.get_secret_value()))
    catalog = CatalogStore(sessions, reference_files(settings)).current()
    today = local_today(settings.tz, utcnow())
    with sessions() as db:
        participant = db.scalar(select(Participant).where(
            Participant.key_hmac == key_hmac(key, settings.ACCESS_KEY_PEPPER.get_secret_value())))
        if participant is None:
            print("Δεν βρέθηκε συμμετέχων με αυτό το κλειδί.", file=sys.stderr)
            return 1
        days = [today - timedelta(days=k) for k in range(args.days - 1, -1, -1)]
        days = [d for d in days if d >= participant.enrollment_date]
        if len(days) < args.days:
            print(f"Προσοχή: ο συμμετέχων γράφτηκε {participant.enrollment_date}· μόνο {len(days)} ημέρες χωρούν.")
        for n, day in enumerate(days):
            created = 0
            for slot, source, items in DEMO_DAYS[n]:
                # «τώρα» = η ώρα του γεύματος εκείνης της ημέρας: ο ίδιος έλεγχος εύρους ημερών με την εφαρμογή
                now = datetime.combine(day, time(SLOT_HOUR[slot]), tzinfo=settings.tz)
                _, new = meal_service.confirm_meal(
                    db, catalog, participant, client_meal_id=uuid.uuid5(NAMESPACE, f"{participant.id}|{day}|{slot}"),
                    eaten_on=day, meal_slot=slot, source=source, settings=settings, now=now,
                    items=[{"food_id": f, "portion": p, "ai_suggested": False} for f, p in items])
                created += new
            meal_service.complete_day(db, participant, day, settings,
                                      datetime.combine(day, time(21, 30), tzinfo=settings.tz))
            print(f"{day}: {len(DEMO_DAYS[n])} γεύματα ({created} νέα), πλήρης ημέρα")
        audit.record(db, "dev_demo_data", participant.id, days=[d.isoformat() for d in days])
        db.commit()
    print("Έτοιμο. Άνοιξε την αρχική με αυτό το κλειδί: ανατροφοδότηση + Krikri στο παρασκήνιο.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
