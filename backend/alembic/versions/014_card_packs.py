"""card_drops: πακέτο ημέρας (cards), tier προαιρετικό

Απόφαση 2026-12-25 (Fridge Fight, PACK-01): μία γραμμή ανά παιδί και ημέρα με τους κωδικούς των καρτών του
πακέτου ([] = άδειο). Το tier των παλιών κανόνων μένει στις παλιές γραμμές. Κανένα νέο στοιχείο για το παιδί: το πακέτο
υπολογίζεται από τα ίδια γεύματα και σβήνει με τον συμμετέχοντα (ανάκληση), όπως πριν.

Revision ID: 014
Revises: 013
Create Date: 2026-12-25
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '014'
down_revision: Union[str, None] = '013'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('card_drops', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cards', sa.JSON(none_as_null=True), nullable=True))
        batch_op.alter_column('tier', existing_type=sa.String(length=8), nullable=True)


def downgrade() -> None:
    op.execute("UPDATE card_drops SET tier = 'common' WHERE tier IS NULL")
    with op.batch_alter_table('card_drops', schema=None) as batch_op:
        batch_op.alter_column('tier', existing_type=sa.String(length=8), nullable=False)
        batch_op.drop_column('cards')
