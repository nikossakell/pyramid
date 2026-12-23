"""
app/services/withdrawal_service.py — ανάκληση συγκατάθεσης = διαγραφή λογαριασμού (Απόφαση 2026-12-13, docs/withdrawal.md).

Από 2026-12-22 την ανάκληση την κάνει ΜΟΝΟ ο Κύριος Ερευνητής από την κονσόλα (POST /admin/participants/{id}/withdraw,
ρόλος pi), αφού το παιδί ή ο γονέας το ζητήσει από την ομάδα. Η εφαρμογή του παιδιού δεν έχει πια ανάκληση.

withdraw(): ΜΙΑ συναλλαγή:
  1. audit `consent_withdrawn` (participant_id, ts· payload μόνο το staff_id, για λογοδοσία)·
  2. γραμμή στο `withdrawals` (participant_id, withdrawn_at)·
  3. purge(): hard delete των γραμμών του κωδικού σε κάθε πίνακα της μελέτης (meal_items, meals, day_status,
     feedback_records, card_drops, help_messages, με τη σειρά των foreign keys) και της γραμμής του
     `participants`· `alerts.participant_id` -> NULL (το alert και το append-only alert_events μένουν, αποσυνδεδεμένα).
Το audit_log ΔΕΝ αγγίζεται (append-only, triggers της 001): οι παλιές του γραμμές μένουν με τον κωδικό, που πλέον δεν
αντιστοιχεί σε κανέναν συμμετέχοντα. Κάθε token του κωδικού δίνει 401 (ο συμμετέχων δεν υπάρχει πια).

purge() είναι idempotent (κωδικός που δεν υπάρχει: 0 γραμμές) και το ξανατρέχει το scripts/apply_withdrawals.py μετά
από κάθε επαναφορά backup. Δεν κάνει commit.
"""
import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core import audit
from app.db.models import (Alert, CardDrop, DayStatus, FeedbackRecord, HelpMessage, Meal, MealItem, Participant,
                           Withdrawal)

WITHDRAWN_EVENT = "consent_withdrawn"


class WithdrawalError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail


def purge(db: Session, participant_id: uuid.UUID) -> dict[str, int]:
    """Hard delete όλων των δεδομένων μελέτης του κωδικού. Επιστρέφει γραμμές ανά πίνακα (και alerts που αποσυνδέθηκαν)."""
    meal_ids = select(Meal.id).where(Meal.participant_id == participant_id)
    statements = {
        "meal_items": delete(MealItem).where(MealItem.meal_id.in_(meal_ids)),
        "meals": delete(Meal).where(Meal.participant_id == participant_id),
        "day_status": delete(DayStatus).where(DayStatus.participant_id == participant_id),
        "feedback_records": delete(FeedbackRecord).where(FeedbackRecord.participant_id == participant_id),
        "card_drops": delete(CardDrop).where(CardDrop.participant_id == participant_id),
        "help_messages": delete(HelpMessage).where(HelpMessage.participant_id == participant_id),
        "alerts_unlinked": update(Alert).where(Alert.participant_id == participant_id).values(participant_id=None),
        "participants": delete(Participant).where(Participant.id == participant_id),
    }
    opts = {"synchronize_session": False}
    counts = {name: db.execute(stmt, execution_options=opts).rowcount for name, stmt in statements.items()}
    db.expunge_all()                 # αντικείμενα που φορτώθηκαν πριν δεν αντιστοιχούν πια σε γραμμές
    return counts


def withdraw(db: Session, participant_id: uuid.UUID, staff_id: uuid.UUID, now: datetime) -> None:
    """Ανάκληση από την κονσόλα και commit. WithdrawalError 409 already_withdrawn (ο κωδικός είναι ήδη στο withdrawals·
    μετά από επαναφορά backup τρέχει το scripts/apply_withdrawals.py) ή 404 not_found (άγνωστος κωδικός)."""
    if db.get(Withdrawal, participant_id) is not None:
        raise WithdrawalError(409, "already_withdrawn")
    if db.get(Participant, participant_id) is None:
        raise WithdrawalError(404, "not_found")
    audit.record(db, WITHDRAWN_EVENT, participant_id, staff_id=str(staff_id))
    db.add(Withdrawal(participant_id=participant_id, withdrawn_at=now))
    db.flush()
    purge(db, participant_id)
    db.commit()


def reapply(db: Session) -> dict[uuid.UUID, dict[str, int]]:
    """Ξανασβήνει τα δεδομένα κάθε κωδικού του withdrawals (μετά από επαναφορά backup). Idempotent. Δεν κάνει commit."""
    return {pid: purge(db, pid) for pid in db.scalars(select(Withdrawal.participant_id).order_by(Withdrawal.withdrawn_at))}
