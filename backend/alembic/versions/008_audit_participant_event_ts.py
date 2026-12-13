"""audit_log (participant_id, event, ts)

Απόφαση 2026-12-13, σημείο 4: σύνθετος δείκτης για τους εσωτερικούς μετρητές του audit (όριο απορρίψεων φωτογραφίας,
όριο ερωτήσεων Βοηθού, επαναλήψεις παραγωγής LLM), που ψάχνουν participant_id = ? AND event = ? AND ts σε εύρος.
Μόνο δείκτης: το audit_log μένει append-only (τα triggers της 001 δεν αγγίζονται).

Revision ID: 008
Revises: 007
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op


revision: str = '008'
down_revision: Union[str, None] = '007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('audit_log', schema=None) as batch_op:
        batch_op.create_index('ix_audit_log_participant_event_ts', ['participant_id', 'event', 'ts'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('audit_log', schema=None) as batch_op:
        batch_op.drop_index('ix_audit_log_participant_event_ts')
