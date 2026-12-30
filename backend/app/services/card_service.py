"""
app/services/card_service.py — πακέτα καρτών του Fridge Fight: νυχτερινή κατανομή (rule_engine.card_rules) και άνοιγμα.

Η κατανομή τρέχει μία φορά τη νύχτα για την ΠΡΟΗΓΟΥΜΕΝΗ ημέρα (app/jobs/daily_card_drops.py), μόνο για ενεργούς
συμμετέχοντες της ομάδας παρέμβασης: ένα πακέτο ο καθένας, συχνά άδειο, ώσπου να μαζέψουν όλες τις κάρτες.
Idempotent: ξανά για την ίδια ημέρα δεν δίνει δεύτερο πακέτο (unique participant + day + rule_id, και έλεγχος πριν την εισαγωγή).
Τέλος μελέτης: αγνοούνται όσοι είχαν τελειώσει ΠΡΙΝ από την ημέρα-στόχο (auth_service.in_study_on). Η τελευταία ημέρα
μελέτης παίρνει κανονικά τις κάρτες της, αν και η εργασία τρέχει την επομένη (το παιδί δεν τις βλέπει: 403).
Με COMPLETE_DAY_MODE=auto η ίδια εργασία σημειώνει ΠΡΩΤΑ την ημέρα πλήρη (meal_service.auto_complete_day) και μετά
μοιράζει τα πακέτα.
DayActivity: επιβεβαιωμένα γεύματα της ημέρας, δήλωση πλήρους ημέρας, ομάδες τροφίμων· ιστορικό από την εγγραφή.
"""
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from rule_engine.card_rules import PACK_RULE_ID, DayActivity, day_score, has_all, open_day_pack, seeded_rng

from app.config import Settings
from app.core import audit
from app.core.clock import local_today, utcnow
from app.db.models import CardDrop, DayStatus, JobRun, Meal, Participant
from app.db.models.enums import Arm, JobStatus
from app.services import meal_service
from app.services.auth_service import in_study_on
from app.services.food_catalog import FoodCatalog


def _activities(db: Session, catalog: FoodCatalog, participant: Participant, until: date) -> dict[date, DayActivity]:
    meals = db.scalars(select(Meal).options(selectinload(Meal.items)).where(
        Meal.participant_id == participant.id, Meal.deleted_at.is_(None),
        Meal.eaten_on >= participant.enrollment_date, Meal.eaten_on <= until))
    counts: dict[date, int] = defaultdict(int)
    groups: dict[date, set] = defaultdict(set)
    for m in meals:
        counts[m.eaten_on] += 1
        groups[m.eaten_on] |= {f.food_group for i in m.items if (f := catalog.get(i.food_id)) is not None}
    completed = set(db.scalars(select(DayStatus.day).where(
        DayStatus.participant_id == participant.id, DayStatus.completed.is_(True), DayStatus.day <= until)))
    days = set(counts) | completed | {until}
    return {d: DayActivity(d, counts.get(d, 0), d in completed, frozenset(groups.get(d, ()))) for d in days}


def _packs(db: Session, participant: Participant, *extra) -> list[CardDrop]:
    """Τα πακέτα του παιδιού (PACK-01), από το νεότερο. Οι παλιές ρίψεις (cards NULL) δεν μετρούν."""
    return list(db.scalars(select(CardDrop).where(CardDrop.participant_id == participant.id, CardDrop.rule_id == PACK_RULE_ID,
                                                  CardDrop.cards.is_not(None), *extra).order_by(CardDrop.day.desc())))


def drop_cards_for(db: Session, catalog: FoodCatalog, participant: Participant, day: date) -> Optional[CardDrop]:
    """Το πακέτο της ημέρας· None αν υπάρχει ήδη ή αν το παιδί έχει όλες τις κάρτες."""
    if db.scalar(select(CardDrop.id).where(CardDrop.participant_id == participant.id, CardDrop.day == day,
                                           CardDrop.rule_id == PACK_RULE_ID)) is not None:
        return None
    acts = _activities(db, catalog, participant, day)
    earlier = _packs(db, participant, CardDrop.day < day)
    # Από ΟΛΑ τα πακέτα, ανοιγμένα ή όχι: ό,τι περιμένει είναι ήδη του παιδιού.
    owned = cards_in(earlier)
    if has_all(owned):
        return None
    # Άδεια πακέτα στη σειρά: μόνο από ημέρες με καταγραφή. Μια κενή ημέρα ούτε μετρά ούτε μηδενίζει.
    dry = 0
    for p in earlier:
        if p.cards:
            break
        dry += 1 if (a := acts.get(p.day)) is not None and a.confirmed_meals > 0 else 0
    logged = sum(1 for d, a in acts.items() if d <= day and a.confirmed_meals > 0)
    pack = open_day_pack(acts[day], logged, owned, dry, seeded_rng(str(participant.id), day))
    row = CardDrop(participant_id=participant.id, day=day, rule_id=pack.rule_id, rule_version=pack.rule_version,
                   cards=list(pack.cards), reason=pack.reason[:200])
    db.add(row)
    audit.record(db, "cards_dropped", participant.id, day=day.isoformat(), rule_ids=[pack.rule_id], cards=list(pack.cards))
    try:
        db.commit()
    except IntegrityError:                     # ταυτόχρονη εκτέλεση: το πακέτο υπάρχει ήδη
        db.rollback()
        return None
    return row


def run_card_drops(db: Session, catalog: FoodCatalog, day: date, settings: Optional[Settings] = None,
                   now: Optional[datetime] = None) -> dict:
    """settings=None (μόνο tests/παλιές κλήσεις): χωρίς έλεγχο τέλους μελέτης και χωρίς αυτόματη πλήρη ημέρα."""
    participants = list(db.scalars(select(Participant).where(
        Participant.active.is_(True), Participant.arm == Arm.INTERVENTION.value,
        Participant.enrollment_date <= day)))
    extra = {}
    if settings is not None:
        participants = [p for p in participants if in_study_on(p, settings, day)]
        if settings.COMPLETE_DAY_MODE == "auto":
            if now is None:
                raise ValueError("now is required with COMPLETE_DAY_MODE=auto")
            extra["auto_completed"] = sum(meal_service.auto_complete_day(db, p, day, settings, now)
                                          for p in participants)
    packs = [row for p in participants if (row := drop_cards_for(db, catalog, p, day)) is not None]
    return {"day": day.isoformat(), "participants": len(participants), "new_packs": len(packs),
            "new_cards": sum(len(row.cards or ()) for row in packs), **extra}


CARD_JOB = "daily_card_drops"


def run_card_job(db: Session, catalog: FoodCatalog, day: date, settings: Settings, clock=utcnow) -> dict:
    """Η νυχτερινή εργασία με καταγραφή στο job_runs (για το /admin/system-status): running -> ok / failed."""
    run = JobRun(job=CARD_JOB, day=day, started_at=clock())
    db.add(run)
    db.commit()
    run_id = run.id
    try:
        summary = run_card_drops(db, catalog, day, settings, clock())
    except Exception:
        db.rollback()
        run = db.get(JobRun, run_id)
        run.status, run.finished_at = JobStatus.FAILED.value, clock()
        db.commit()
        raise
    run = db.get(JobRun, run_id)
    run.status, run.finished_at, run.count = JobStatus.OK.value, clock(), summary["new_cards"]
    db.commit()
    return summary


def last_card_job(db: Session) -> Optional[JobRun]:
    return db.scalar(select(JobRun).where(JobRun.job == CARD_JOB).order_by(JobRun.started_at.desc(), JobRun.id.desc())
                     .limit(1))


def next_pack_at(settings: Settings, now: datetime) -> datetime:
    """Η επόμενη στιγμή (UTC) που θα υπάρχει καινούριο πακέτο: CARD_PACK_HOUR στην APP_TIMEZONE, αυστηρά μετά το now."""
    today = local_today(settings.tz, now)
    for day in (today, today + timedelta(days=1)):
        at = datetime.combine(day, time(settings.CARD_PACK_HOUR), settings.tz).astimezone(timezone.utc)
        if at > now:
            return at
    return at


def ensure_yesterday_pack(db: Session, catalog: FoodCatalog, participant: Participant, settings: Settings, now: datetime) -> None:
    """Το χθεσινό πακέτο, αν πέρασε η CARD_PACK_HOUR και η νυχτερινή εργασία δεν το έφτιαξε. Ίδιες προϋποθέσεις και ίδια
    πιθανότητα με εκείνη (seeded_rng), και idempotent. Παλιότερες ημέρες: μόνο με daily_card_drops --date."""
    today = local_today(settings.tz, now)
    day = today - timedelta(days=1)
    if now.astimezone(settings.tz).hour < settings.CARD_PACK_HOUR or participant.arm != Arm.INTERVENTION.value \
            or not participant.active or participant.enrollment_date > day or not in_study_on(participant, settings, day):
        return
    drop_cards_for(db, catalog, participant, day)


def list_cards(db: Session, participant: Participant) -> list[CardDrop]:
    return _packs(db, participant)


def open_card(db: Session, participant: Participant, card_id: uuid.UUID, now: datetime) -> Optional[CardDrop]:
    card = db.get(CardDrop, card_id)
    if card is None or card.participant_id != participant.id:
        return None                            # ξένη κάρτα: 404 (όχι 403)
    if card.opened_at is None:
        card.opened_at = now
        audit.record(db, "card_opened", participant.id, card_id=str(card.id))
        db.commit()
    return card


# ---------- Fridge Fight (docs/game/PLAN.md §3, §8) ----------

MAX_LEVELS = 84


def logged_days(db: Session, participant: Participant, today: date) -> int:
    """Ημέρες (έως και σήμερα, APP_TIMEZONE) με τουλάχιστον ένα επιβεβαιωμένο γεύμα που δεν διαγράφηκε."""
    return db.scalar(select(func.count(func.distinct(Meal.eaten_on))).where(
        Meal.participant_id == participant.id, Meal.deleted_at.is_(None), Meal.eaten_on <= today)) or 0


def levels_open(days: int) -> int:
    """1 πριν από κάθε καταγραφή, 3 με την πρώτη, μετά +1 ανά ημέρα καταγραφής, έως 84."""
    return 1 if days <= 0 else min(MAX_LEVELS, days + 2)


def cards_in(packs: Iterable[CardDrop]) -> set[str]:
    """Οι κάρτες των πακέτων. Οι τρεις αρχικές δεν βγαίνουν από πακέτο: τις προσθέτει το παιχνίδι."""
    return {c for p in packs for c in p.cards or ()}


@dataclass(frozen=True)
class GameState:
    levels_open: int
    cards: list[str]                   # μόνο από ανοιγμένα πακέτα
    day: date
    meals: int                         # της σημερινής ημέρας, όσα μετρούν για το αυριανό πακέτο
    groups: int


def game_state(db: Session, catalog: FoodCatalog, participant: Participant, today: date) -> GameState:
    meals, groups = day_score(_activities(db, catalog, participant, today)[today])
    return GameState(levels_open(logged_days(db, participant, today)),
                     sorted(cards_in(_packs(db, participant, CardDrop.opened_at.is_not(None)))), today, meals, groups)
