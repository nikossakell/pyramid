"""meal item soft delete

Απόφαση 2026-12-10 (docs/decisions/2026-12-10_portion_and_deletion.txt): το παιδί διαγράφει ένα τρόφιμο ή ολόκληρο
γεύμα ΜΟΝΟ όσο eaten_on == σήμερα. Soft delete: meal_items.deleted_at (όπως το meals.deleted_at). Καμία γραμμή δεν
σβήνεται· οι υπάρχουσες μένουν ενεργές (NULL).

Revision ID: 006
Revises: 005
Create Date: 2026-12-10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '006'
down_revision: Union[str, None] = '005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('meal_items', schema=None) as batch_op:
        batch_op.add_column(sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('meal_items', schema=None) as batch_op:
        batch_op.drop_column('deleted_at')
