"""
/days — «πλήρης ημέρα» (Απόφαση 2026-12-17: αυτόματη, COMPLETE_DAY_MODE=auto).
GET /days?from=&to=: [{day, completed}] για κάθε ημέρα του εύρους (S04, S12). Δεν λέει ΠΟΙΟΣ τη σημείωσε πλήρη. Πρώτα
σημειώνει πλήρεις όσες ημέρες του εύρους πέρασαν με ≥ AUTO_COMPLETE_MIN_MEALS γεύματα και δεν τις πρόλαβε η νυχτερινή
εργασία (meal_service.catch_up_auto_complete). Η σημερινή δεν γίνεται πλήρης πριν τελειώσει.
POST /days/{day}/complete: δήλωση «κατέγραψα όλη την ημέρα» (≥ 2 γεύματα). Το PWA δεν τη χρησιμοποιεί πια· μένει για
scripts (dev_demo_days) και για COMPLETE_DAY_MODE=declared. Υπερισχύει της αυτόματης σήμανσης.
"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.core.clock import local_today
from app.dependencies import CurrentParticipant, DbDep, NowDep, SettingsDep
from app.schemas.meal import DayOut
from app.services import meal_service

router = APIRouter(prefix="/days", tags=["days"])


@router.get("", response_model=list[DayOut],
            summary="Ποιες ημέρες είναι πλήρεις (προεπιλογή: σήμερα, έως 31 ημέρες)")
def list_days(participant: CurrentParticipant, db: DbDep, settings: SettingsDep, now: NowDep,
              from_: Optional[date] = Query(None, alias="from"), to: Optional[date] = Query(None)):
    today = local_today(settings.tz, now)
    start, end = from_ or to or today, to or from_ or today
    try:
        meal_service.catch_up_auto_complete(db, participant, start, end, settings, now)
        days = meal_service.list_days(db, participant, start, end)
    except meal_service.MealError as e:
        raise HTTPException(e.status_code, e.detail) from None
    return [DayOut(day=d, completed=c) for d, c in days]


@router.post("/{day}/complete", response_model=DayOut,
             summary="Δήλωση «κατέγραψα όλη την ημέρα» (χρειάζεται τουλάχιστον ένα γεύμα)")
def complete(day: date, participant: CurrentParticipant, db: DbDep, settings: SettingsDep, now: NowDep):
    try:
        status = meal_service.complete_day(db, participant, day, settings, now)
    except meal_service.MealError as e:
        raise HTTPException(e.status_code, e.detail) from None
    return DayOut(day=status.day, completed=status.completed)
