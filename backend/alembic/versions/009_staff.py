"""staff

Απόφαση 2026-12-13 (docs/decisions/2026-12-13_admin_console.txt, docs/admin_console.md): λογαριασμοί προσωπικού της
κονσόλας με κλειδί + υποχρεωτικό TOTP. Αντικαθιστά το κοινό X-Admin-Token. Χωριστός πίνακας, καμία σχέση με τους
participants.

Revision ID: 009
Revises: 008
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '009'
down_revision: Union[str, None] = '008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('staff',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('label', sa.String(length=32), nullable=False),
    sa.Column('role', sa.String(length=8), nullable=False),
    sa.Column('key_hmac', sa.String(length=64), nullable=False),
    sa.Column('totp_secret_enc', sa.Text(), nullable=False),
    sa.Column('totp_last_step', sa.BigInteger(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('failed_attempts', sa.Integer(), nullable=False),
    sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("role IN ('pi', 'oncall')", name=op.f('ck_staff_role')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_staff')),
    sa.UniqueConstraint('key_hmac', name=op.f('uq_staff_key_hmac')),
    sa.UniqueConstraint('label', name=op.f('uq_staff_label'))
    )


def downgrade() -> None:
    op.drop_table('staff')
