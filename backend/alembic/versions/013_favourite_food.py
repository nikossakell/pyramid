"""participants.favourite_food_id

Απόφαση 2026-12-17: το «αγαπημένο φαγητό» του παιδιού δεν μένει πια στη συσκευή (localStorage) αλλά στο προφίλ, ώστε να
είναι ίδιο σε κάθε συσκευή. Δεν είναι ελεύθερο κείμενο: είναι ένα food_id του καταλόγου (το διαλέγει το παιδί από την
αναζήτηση), άρα δεν μπορεί να κρατά όνομα ή άλλο προσωπικό στοιχείο. Μπαίνει μία φορά (S03 ή, αν παραλείφθηκε, S17).
Χωρίς foreign key στο foods: ο κατάλογος ξαναφορτώνεται με `make seed`· το food_id ελέγχεται στο PATCH /me και το
/me το αγνοεί αν δεν υπάρχει πια στον κατάλογο. Σβήνει με τη γραμμή του συμμετέχοντα (ανάκληση).

Revision ID: 013
Revises: 012
Create Date: 2026-12-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '013'
down_revision: Union[str, None] = '012'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('participants', schema=None) as batch_op:
        batch_op.add_column(sa.Column('favourite_food_id', sa.String(length=64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('participants', schema=None) as batch_op:
        batch_op.drop_column('favourite_food_id')
