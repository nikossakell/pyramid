"""
app/db/models/withdrawal.py — ανακλήσεις συγκατάθεσης (Απόφαση 2026-12-13, docs/withdrawal.md).

Μία γραμμή ανά συμμετέχοντα που ανακλήθηκε (από 2026-12-22 μόνο από την κονσόλα, POST /admin/participants/{id}/withdraw): μόνο ο κωδικός και η χρονοσφραγίδα.
ΧΩΡΙΣ foreign key: η γραμμή του participants σβήνεται στην ίδια συναλλαγή, ενώ αυτή μένει. Χρησιμεύει (α) στον
Κύριο Ερευνητή (GET /admin/withdrawals), για να καταστρέψει την αντιστοίχιση ονόματος ↔ κωδικού και τα έντυπα, και
(β) στο scripts/apply_withdrawals.py, που ξανασβήνει τα δεδομένα αυτών των κωδικών μετά από κάθε επαναφορά backup.
"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Withdrawal(Base):
    __tablename__ = "withdrawals"

    participant_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    withdrawn_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
