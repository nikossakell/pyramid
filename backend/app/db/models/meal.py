"""
app/db/models/meal.py — γεύματα που ΕΠΙΒΕΒΑΙΩΣΕ το παιδί (R3, Κανόνας 3) και η δήλωση «πλήρης ημέρα».

Οι προτάσεις του AI (φωτογραφία, κείμενο) δεν αποθηκεύονται ποτέ· αποθηκεύεται μόνο η λίστα που στέλνει το παιδί
στο /meals/confirm. Το ai_suggested λέει μόνο αν το επιβεβαιωμένο τρόφιμο είχε προταθεί, για την έρευνα.
Τα grams τα υπολογίζει ο server από τη μερίδα (ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ: μερίδες σε γραμμάρια). Δεν υπάρχει πουθενά
πίνακας ή στήλη εικόνας (Κανόνας 7).

Διαγραφή (Απόφαση 2026-12-10): ΜΟΝΟ soft delete (deleted_at) γεύματος ή τροφίμου, και μόνο όσο eaten_on == σήμερα
(meal_service). Το Meal.items περιέχει ΜΟΝΟ τα μη διαγραμμένα τρόφιμα, άρα κάθε χρήση (/meals, feedback, rule engine,
κάρτες, idempotency) τα αγνοεί χωρίς δικό της φίλτρο· όλες οι γραμμές μένουν στη βάση (all_items, μόνο ανάγνωση).
Η μερίδα δεν αλλάζει ποτέ μετά το /meals/confirm.
"""
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Date, DateTime, Float, ForeignKey, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import utcnow

from ..base import Base
from .enums import CompletedBy, MealSlot, MealSource, Portion, check_in


class Meal(Base):
    __tablename__ = "meals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("participants.id"))
    eaten_on: Mapped[date] = mapped_column(Date)
    meal_slot: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(8))
    # Κλειδί idempotency από τον client (ουρά offline του PWA): ίδιο κλειδί = το ίδιο γεύμα, ποτέ δεύτερο. NULL μόνο
    # σε γεύματα που δεν ήρθαν από το API (seed, γραμμές πριν τη μετάβαση 002).
    client_meal_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))   # soft delete (μόνο σήμερα)

    # Μόνο τα ενεργά τρόφιμα (deleted_at IS NULL). Η εγγραφή γίνεται από εδώ (confirm)· η διαγραφή είναι soft.
    items: Mapped[list["MealItem"]] = relationship(
        primaryjoin="and_(Meal.id == MealItem.meal_id, MealItem.deleted_at.is_(None))",
        cascade="all, delete-orphan", order_by="MealItem.position", overlaps="all_items,meal")
    # Όλα τα τρόφιμα, και τα διαγραμμένα (έλεγχος, εξαγωγή). Μόνο ανάγνωση.
    all_items: Mapped[list["MealItem"]] = relationship(viewonly=True, order_by="MealItem.position")

    __table_args__ = (
        CheckConstraint(check_in("meal_slot", MealSlot), name="meal_slot"),
        CheckConstraint(check_in("source", MealSource), name="source"),
        Index("ix_meals_participant_day", "participant_id", "eaten_on"),
        UniqueConstraint("participant_id", "client_meal_id"),
    )


class MealItem(Base):
    __tablename__ = "meal_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    meal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meals.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(default=0)          # σειρά όπως την έστειλε το παιδί
    food_id: Mapped[str] = mapped_column(String(64))
    portion: Mapped[str] = mapped_column(String(8))
    grams: Mapped[float] = mapped_column(Float)
    ai_suggested: Mapped[bool] = mapped_column(default=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))   # soft delete (μόνο σήμερα)

    meal: Mapped[Meal] = relationship(viewonly=True, overlaps="items,all_items")

    __table_args__ = (
        CheckConstraint(check_in("portion", Portion), name="portion"),
        CheckConstraint("grams > 0", name="grams_positive"),
    )


class DayStatus(Base):
    """ΠΡΟΣΧΕΔΙΟ (ΑΝΟΙΧΤΗ ΑΠΟΦΑΣΗ: πλήρης ημέρα): την «πλήρη ημέρα» τη δηλώνει το παιδί (completed_by=child) ή, με
    COMPLETE_DAY_MODE=auto, τη σημειώνει η νυχτερινή εργασία (completed_by=auto). NULL όσο δεν είναι πλήρης."""
    __tablename__ = "day_status"

    id: Mapped[int] = mapped_column(primary_key=True)
    participant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("participants.id"))
    day: Mapped[date] = mapped_column(Date)
    completed: Mapped[bool] = mapped_column(default=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_by: Mapped[Optional[str]] = mapped_column(String(8))

    __table_args__ = (
        UniqueConstraint("participant_id", "day"),
        CheckConstraint(check_in("completed_by", CompletedBy), name="completed_by"),
    )
