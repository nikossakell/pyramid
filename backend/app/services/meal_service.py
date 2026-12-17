"""
app/services/meal_service.py — επιβεβαίωση, λίστα και διαγραφή γευμάτων / τροφίμων· δήλωση «πλήρης ημέρα».

R3 (Κανόνας 3): αποθηκεύεται ΜΟΝΟ ό,τι στέλνει το παιδί στο /meals/confirm. Τα grams τα υπολογίζει ο server από τη
μερίδα του τροφίμου· ο client δεν στέλνει ποτέ γραμμάρια και δεν τα παίρνει πίσω (R1).
Ημερομηνίες: «σήμερα» στη ζώνη APP_TIMEZONE· γεύμα και «πλήρης ημέρα» από σήμερα έως MEAL_BACKDATE_DAYS πριν.
Idempotency: το client_meal_id είναι μοναδικό ανά συμμετέχοντα. Ίδιο κλειδί με ίδιο περιεχόμενο -> το υπάρχον γεύμα
(created=False), χωρίς νέα γραμμή και ΠΡΙΝ από τον έλεγχο ημερομηνίας (η ουρά offline μπορεί να ξαναστείλει μετά από
ημέρες). Ίδιο κλειδί με άλλο περιεχόμενο, ή για γεύμα που διαγράφηκε (ή που του διαγράφηκε τρόφιμο) -> 409.
Μερίδα (Απόφαση 2026-12-10): γράφεται μία φορά στο confirm και δεν αλλάζει ποτέ· δεν υπάρχει λειτουργία επεξεργασίας.
Διαγραφή (Απόφαση 2026-12-10): τρόφιμο ή ολόκληρο γεύμα, soft delete, ΜΟΝΟ αν το γεύμα είναι του παιδιού και
eaten_on == σήμερα (APP_TIMEZONE, ρολόι του server). Αλλιώς 409 meal_locked· γεύμα άλλου παιδιού ή ήδη διαγραμμένο: 404.
Άρα γεύμα που καταγράφηκε σήμερα για χθες (backdated) ΔΕΝ διαγράφεται: τα δεδομένα των προηγούμενων ημερών δεν
αλλάζουν ποτέ. Η διαγραφή του τελευταίου τροφίμου διαγράφει και το γεύμα. Audit: meal_item_deleted / meal_deleted.
Πλήρης ημέρα και διαγραφή: αν μετά από διαγραφή (τροφίμου ή γεύματος) η ημέρα έχει λιγότερα από
MIN_FOODS_FOR_COMPLETE_DAY τρόφιμα, παύει να είναι πλήρης (completed=False, audit day_reopened). Με ≥ 2 τρόφιμα
μένει πλήρης, ακόμα κι αν έμεινε ένα γεύμα (το όριο των δύο γευμάτων ελέγχεται μόνο στη δήλωση).
Πλήρης ημέρα (Απόφαση 2026-12-17, COMPLETE_DAY_MODE=auto, προεπιλογή): ημέρα που ΠΕΡΑΣΕ (APP_TIMEZONE) με
≥ AUTO_COMPLETE_MIN_MEALS γεύματα· τη σημειώνει η νυχτερινή εργασία (auto_complete_day, completed_by=auto) και, για όσες
δεν πρόλαβε (π.χ. γεύμα που γράφτηκε το πρωί για χθες ή εργασία που δεν έτρεξε), το GET /days (catch_up_auto_complete).
Η σημερινή ημέρα δεν γίνεται ποτέ πλήρης πριν τελειώσει. Η δήλωση του παιδιού (complete_day, ≥ 2 γεύματα,
completed_by=child) μένει μόνο στο API (το PWA δεν έχει πια κουμπί).
Η δήλωση υπερισχύει: ημέρα «auto» που τη δηλώνει το παιδί γίνεται «child»· το αντίστροφο δεν γίνεται ποτέ.
Τα σφάλματα είναι MealError(status, detail) και τα μετατρέπει σε HTTP το api/.
"""
import uuid
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.core import audit
from app.core.clock import local_today
from app.db.models import DayStatus, Meal, MealItem, Participant
from app.db.models.enums import CompletedBy
from app.services.food_catalog import FoodCatalog

MAX_ITEMS_PER_MEAL = 10       # όπως η προδιαγραφή
MAX_LIST_RANGE_DAYS = 31      # ΠΡΟΣΧΕΔΙΟ: μέγιστο εύρος του GET /meals και του GET /days
# «Πλήρης ημέρα» μόνο με τουλάχιστον δύο γεύματα (ίδιο όριο με το κουμπί «Κατέγραψες όλα τα σημερινά;» του PWA). Μια
# ημέρα «πλήρης» με ελάχιστα γεύματα θα μετρούσε στον rule engine ως πολύ χαμηλή πρόσληψη χωρίς λόγο.
MIN_MEALS_FOR_COMPLETE_DAY = 2
# Πλήρης ημέρα που της διαγράφονται τρόφιμα και μένει με λιγότερα από τόσα παύει να είναι πλήρης (Απόφαση 2026-12-10).
MIN_FOODS_FOR_COMPLETE_DAY = 2


class MealError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail


def allowed_days(settings: Settings, now: datetime) -> tuple[date, date]:
    today = local_today(settings.tz, now)
    return today - timedelta(days=settings.MEAL_BACKDATE_DAYS), today


def _check_day(day: date, settings: Settings, now: datetime, detail: str) -> None:
    first, last = allowed_days(settings, now)
    if not first <= day <= last:
        raise MealError(422, detail)


def _same_meal(meal: Meal, eaten_on: date, meal_slot: str, source: str, items: list[dict]) -> bool:
    return (meal.eaten_on, meal.meal_slot, meal.source) == (eaten_on, meal_slot, source) and \
        [(i.food_id, i.portion, i.ai_suggested) for i in meal.items] == \
        [(i["food_id"], i["portion"], i["ai_suggested"]) for i in items]


def _replay(db: Session, participant: Participant, client_meal_id: uuid.UUID, eaten_on: date, meal_slot: str,
            source: str, items: list[dict]) -> Optional[Meal]:
    """Το γεύμα που έχει ήδη αυτό το client_meal_id (None αν δεν υπάρχει)· 409 αν διαφέρει ή έχει διαγραφεί."""
    existing = db.scalar(select(Meal).options(selectinload(Meal.items)).where(
        Meal.participant_id == participant.id, Meal.client_meal_id == client_meal_id))
    if existing is None:
        return None
    if existing.deleted_at is not None or not _same_meal(existing, eaten_on, meal_slot, source, items):
        raise MealError(409, "client_meal_id_conflict")
    return existing


def confirm_meal(db: Session, catalog: FoodCatalog, participant: Participant, *, client_meal_id: uuid.UUID,
                 eaten_on: date, meal_slot: str, source: str, items: list[dict], settings: Settings,
                 now: datetime) -> tuple[Meal, bool]:
    """Επιστρέφει (γεύμα, created). created=False: επανάληψη του ίδιου client_meal_id, τίποτα νέο δεν γράφτηκε."""
    existing = _replay(db, participant, client_meal_id, eaten_on, meal_slot, source, items)
    if existing is not None:
        audit.record(db, "meal_confirm_repeated", participant.id, meal_id=str(existing.id))
        db.commit()
        return existing, False
    _check_day(eaten_on, settings, now, "eaten_on_out_of_range")
    if not 1 <= len(items) <= MAX_ITEMS_PER_MEAL:
        raise MealError(422, "bad_item_count")
    unknown = [i["food_id"] for i in items if catalog.get(i["food_id"]) is None]
    if unknown:
        raise MealError(422, "unknown_food_id")
    meal = Meal(participant_id=participant.id, client_meal_id=client_meal_id, eaten_on=eaten_on, meal_slot=meal_slot,
                source=source)
    meal.items = [MealItem(position=n, food_id=i["food_id"], portion=i["portion"], ai_suggested=i["ai_suggested"],
                           grams=catalog.grams(i["food_id"], i["portion"])) for n, i in enumerate(items)]
    db.add(meal)
    try:
        db.flush()
        audit.record(db, "meal_confirmed", participant.id, meal_id=str(meal.id), source=source, meal_slot=meal_slot,
                     eaten_on=eaten_on.isoformat(), n_items=len(items),
                     n_ai_suggested=sum(1 for i in items if i["ai_suggested"]))
        db.commit()
    except IntegrityError:                 # ταυτόχρονη αποστολή του ίδιου client_meal_id: κέρδισε η άλλη
        db.rollback()
        existing = _replay(db, participant, client_meal_id, eaten_on, meal_slot, source, items)
        if existing is None:
            raise
        return existing, False
    return meal, True


def list_meals(db: Session, participant: Participant, start: date, end: date) -> list[Meal]:
    if start > end or (end - start).days >= MAX_LIST_RANGE_DAYS:
        raise MealError(422, "bad_date_range")
    return list(db.scalars(
        select(Meal).options(selectinload(Meal.items))
        .where(Meal.participant_id == participant.id, Meal.deleted_at.is_(None),
               Meal.eaten_on >= start, Meal.eaten_on <= end)
        .order_by(Meal.eaten_on, Meal.created_at)))


def _deletable_meal(db: Session, participant: Participant, meal_id: uuid.UUID, settings: Settings,
                    now: datetime) -> Meal:
    """Το γεύμα, αν το παιδί μπορεί να το αλλάξει τώρα. 404: δεν υπάρχει, είναι άλλου παιδιού ή ήδη διαγραμμένο.
    409 meal_locked: eaten_on ≠ σήμερα (και για backdated γεύμα που καταγράφηκε σήμερα)."""
    meal: Optional[Meal] = db.get(Meal, meal_id)
    if meal is None or meal.participant_id != participant.id or meal.deleted_at is not None:
        raise MealError(404, "not_found")          # και για γεύμα άλλου παιδιού: 404, όχι 403
    if meal.eaten_on != local_today(settings.tz, now):
        raise MealError(409, "meal_locked")
    return meal


def delete_meal(db: Session, participant: Participant, meal_id: uuid.UUID, settings: Settings, now: datetime) -> None:
    meal = _deletable_meal(db, participant, meal_id, settings, now)
    meal.deleted_at = now
    audit.record(db, "meal_deleted", participant.id, meal_id=str(meal.id), eaten_on=meal.eaten_on.isoformat(),
                 food_ids=[i.food_id for i in meal.items], at=now.isoformat())
    _reopen_if_too_few_foods(db, participant, meal.eaten_on)
    db.commit()


def delete_meal_item(db: Session, participant: Participant, meal_id: uuid.UUID, item_id: uuid.UUID,
                     settings: Settings, now: datetime) -> bool:
    """Soft delete ενός τροφίμου. True αν ήταν το τελευταίο, οπότε διαγράφηκε και το γεύμα. Ήδη διαγραμμένο: 404."""
    meal = _deletable_meal(db, participant, meal_id, settings, now)
    item = next((i for i in meal.items if i.id == item_id), None)
    if item is None:
        raise MealError(404, "not_found")
    item.deleted_at = now
    audit.record(db, "meal_item_deleted", participant.id, meal_id=str(meal.id), food_id=item.food_id,
                 eaten_on=meal.eaten_on.isoformat(), at=now.isoformat())
    last = all(i is item for i in meal.items)
    if last:
        meal.deleted_at = now
        audit.record(db, "meal_deleted", participant.id, meal_id=str(meal.id), eaten_on=meal.eaten_on.isoformat(),
                     food_ids=[item.food_id], at=now.isoformat(), reason="last_item")
    _reopen_if_too_few_foods(db, participant, meal.eaten_on)
    db.commit()
    return last


def _count_foods(db: Session, participant: Participant, day: date) -> int:
    """Τρόφιμα της ημέρας που δεν έχουν διαγραφεί, σε γεύματα που δεν έχουν διαγραφεί."""
    db.flush()                             # τα deleted_at της τρέχουσας διαγραφής μετράνε
    return db.scalar(select(func.count(MealItem.id)).join(Meal, Meal.id == MealItem.meal_id).where(
        Meal.participant_id == participant.id, Meal.eaten_on == day, Meal.deleted_at.is_(None),
        MealItem.deleted_at.is_(None))) or 0


def _reopen_if_too_few_foods(db: Session, participant: Participant, day: date) -> bool:
    """Μετά από διαγραφή: πλήρης ημέρα με < MIN_FOODS_FOR_COMPLETE_DAY τρόφιμα γίνεται ξανά μη πλήρης. True αν άλλαξε.
    Δεν κάνει commit (το κάνει η διαγραφή, ώστε διαγραφή και αλλαγή ημέρας να γράφονται μαζί)."""
    status = _day_status(db, participant, day)
    if status is None or not status.completed:
        return False
    n_foods = _count_foods(db, participant, day)
    if n_foods >= MIN_FOODS_FOR_COMPLETE_DAY:
        return False
    was = status.completed_by
    status.completed, status.completed_at, status.completed_by = False, None, None
    audit.record(db, "day_reopened", participant.id, day=day.isoformat(), n_foods=n_foods, was=was,
                 reason="too_few_foods")
    return True


def _count_meals(db: Session, participant: Participant, day: date) -> int:
    return len(db.scalars(select(Meal.id).where(Meal.participant_id == participant.id, Meal.eaten_on == day,
                                                 Meal.deleted_at.is_(None))).all())


def _day_status(db: Session, participant: Participant, day: date) -> Optional[DayStatus]:
    return db.scalar(select(DayStatus).where(DayStatus.participant_id == participant.id, DayStatus.day == day))


def complete_day(db: Session, participant: Participant, day: date, settings: Settings, now: datetime) -> DayStatus:
    _check_day(day, settings, now, "day_out_of_range")
    n_meals = _count_meals(db, participant, day)
    if n_meals < MIN_MEALS_FOR_COMPLETE_DAY:
        raise MealError(422, "day_has_too_few_meals")
    status = _day_status(db, participant, day)
    if status is None:
        status = DayStatus(participant_id=participant.id, day=day)
        db.add(status)
    if not status.completed:
        status.completed, status.completed_at, status.completed_by = True, now, CompletedBy.CHILD.value
        audit.record(db, "day_completed", participant.id, day=day.isoformat(), n_meals=n_meals,
                     by=CompletedBy.CHILD.value)
    elif status.completed_by == CompletedBy.AUTO.value:      # η δήλωση του παιδιού υπερισχύει της αυτόματης
        status.completed_by = CompletedBy.CHILD.value
        audit.record(db, "day_completed", participant.id, day=day.isoformat(), n_meals=n_meals,
                     by=CompletedBy.CHILD.value, was=CompletedBy.AUTO.value)
    try:
        db.commit()
    except IntegrityError:                 # ταυτόχρονο αίτημα για την ίδια ημέρα: υπάρχει ήδη
        db.rollback()
        status = db.scalar(select(DayStatus).where(DayStatus.participant_id == participant.id, DayStatus.day == day))
    return status


def auto_complete_day(db: Session, participant: Participant, day: date, settings: Settings, now: datetime) -> bool:
    """Νυχτερινή εργασία, ΜΟΝΟ με COMPLETE_DAY_MODE=auto: σημειώνει πλήρη την ημέρα αν έχει ≥ AUTO_COMPLETE_MIN_MEALS
    επιβεβαιωμένα γεύματα. True αν τη σημείωσε τώρα. Δεν αγγίζει ημέρα που είναι ήδη πλήρης (δήλωση ή auto)."""
    if settings.COMPLETE_DAY_MODE != "auto":
        return False
    n_meals = _count_meals(db, participant, day)
    if n_meals < settings.AUTO_COMPLETE_MIN_MEALS:
        return False
    status = _day_status(db, participant, day)
    if status is not None and status.completed:
        return False
    if status is None:
        status = DayStatus(participant_id=participant.id, day=day)
        db.add(status)
    status.completed, status.completed_at, status.completed_by = True, now, CompletedBy.AUTO.value
    audit.record(db, "day_completed", participant.id, day=day.isoformat(), n_meals=n_meals, by=CompletedBy.AUTO.value)
    try:
        db.commit()
    except IntegrityError:                 # το παιδί τη δήλωσε την ίδια στιγμή: μένει η δήλωσή του
        db.rollback()
        return False
    return True


def catch_up_auto_complete(db: Session, participant: Participant, start: date, end: date, settings: Settings,
                           now: datetime) -> int:
    """GET /days, μόνο με COMPLETE_DAY_MODE=auto: σημειώνει πλήρεις τις ημέρες του εύρους που ΠΕΡΑΣΑΝ (πριν από σήμερα,
    APP_TIMEZONE) με ≥ AUTO_COMPLETE_MIN_MEALS γεύματα και δεν είναι ήδη πλήρεις. Πόσες σημείωσε τώρα."""
    if settings.COMPLETE_DAY_MODE != "auto":
        return 0
    last = min(end, local_today(settings.tz, now) - timedelta(days=1))
    if start > last or (last - start).days >= MAX_LIST_RANGE_DAYS:
        return 0
    counts = db.execute(select(Meal.eaten_on, func.count(Meal.id)).where(
        Meal.participant_id == participant.id, Meal.eaten_on >= start, Meal.eaten_on <= last,
        Meal.deleted_at.is_(None)).group_by(Meal.eaten_on)).all()
    candidates = sorted(d for d, n in counts if n >= settings.AUTO_COMPLETE_MIN_MEALS)
    if not candidates:
        return 0
    done = set(db.scalars(select(DayStatus.day).where(DayStatus.participant_id == participant.id,
                                                      DayStatus.completed.is_(True), DayStatus.day.in_(candidates))))
    return sum(auto_complete_day(db, participant, d, settings, now) for d in candidates if d not in done)


def list_days(db: Session, participant: Participant, start: date, end: date) -> list[tuple[date, bool]]:
    """Κάθε ημέρα του εύρους (έως MAX_LIST_RANGE_DAYS) με το αν είναι πλήρης· ημέρα χωρίς εγγραφή: όχι πλήρης."""
    if start > end or (end - start).days >= MAX_LIST_RANGE_DAYS:
        raise MealError(422, "bad_date_range")
    completed = set(db.scalars(select(DayStatus.day).where(
        DayStatus.participant_id == participant.id, DayStatus.completed.is_(True),
        DayStatus.day >= start, DayStatus.day <= end)))
    return [(d, d in completed) for d in (start + timedelta(days=k) for k in range((end - start).days + 1))]
