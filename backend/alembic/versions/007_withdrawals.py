"""withdrawals

Απόφαση 2026-12-13 (docs/decisions/2026-12-13_withdrawal_and_audit.txt, docs/withdrawal.md): ανάκληση συγκατάθεσης
από την εφαρμογή = διαγραφή λογαριασμού.
- withdrawals: participant_id (PK) και withdrawn_at, χωρίς foreign key (η γραμμή του participants σβήνεται).
- alerts.participant_id γίνεται nullable: μετά την ανάκληση το alert μένει (καταγραφή ασφάλειας, το alert_events είναι
  append-only και δείχνει σε αυτό), αλλά χωρίς σύνδεση με τον κωδικό. Κανένα trigger δεν αλλάζει.

Revision ID: 007
Revises: 006
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '007'
down_revision: Union[str, None] = '006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('withdrawals',
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('withdrawn_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('participant_id', name=op.f('pk_withdrawals'))
    )
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.alter_column('participant_id', existing_type=sa.Uuid(), nullable=True)


def downgrade() -> None:
    # Αν υπάρχει ήδη alert χωρίς κωδικό (μετά από ανάκληση), η στήλη ΜΕΝΕΙ nullable: το alert δεν σβήνεται (το
    # append-only alert_events δείχνει σε αυτό) και ο κωδικός δεν επιστρέφει. Αλλιώς ξαναγίνεται NOT NULL.
    unlinked = op.get_bind().execute(sa.text("SELECT count(*) FROM alerts WHERE participant_id IS NULL")).scalar()
    if not unlinked:
        with op.batch_alter_table('alerts', schema=None) as batch_op:
            batch_op.alter_column('participant_id', existing_type=sa.Uuid(), nullable=False)
    op.drop_table('withdrawals')
