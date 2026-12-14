"""risk alerts

Απόφαση 2026-12-13 (docs/decisions/2026-12-13_admin_console.txt, σημεία 1, 2, 4): αυτόματα alerts κινδύνου.
- alerts.severity (high | medium, υπάρχοντα: high), alerts.source (manual | auto, υπάρχοντα: manual),
  alerts.blocks_feedback (υπάρχοντα: true, όπως ο κανόνας που ίσχυε για κάθε ανοιχτό safety alert).
- alert_events.actor_role (pi | oncall | system· null για CLI και για τα παλιά γεγονότα) και alert_events.count
  (μόνο repeat_signal)· νέα γεγονότα repeat_signal, escalated. Το alert_events μένει append-only: στην PostgreSQL
  ADD COLUMN / αλλαγή CHECK χωρίς να αγγιχτούν γραμμές· στο SQLite ο πίνακας ξαναχτίζεται (batch), οπότε οι triggers
  της 004 σβήνονται πριν και ξαναμπαίνουν μετά.

Revision ID: 010
Revises: 009
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '010'
down_revision: Union[str, None] = '009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EVENTS_OLD = "event IN ('created', 'status_changed', 'note_updated')"
EVENTS_NEW = "event IN ('created', 'status_changed', 'note_updated', 'repeat_signal', 'escalated')"


def _sqlite_triggers(create: bool) -> None:
    if op.get_bind().dialect.name != "sqlite":
        return
    if create:
        op.execute("CREATE TRIGGER alert_events_no_update BEFORE UPDATE ON alert_events "
                   "BEGIN SELECT RAISE(ABORT, 'alert_events is append-only'); END")
        op.execute("CREATE TRIGGER alert_events_no_delete BEFORE DELETE ON alert_events "
                   "BEGIN SELECT RAISE(ABORT, 'alert_events is append-only'); END")
    else:
        op.execute("DROP TRIGGER IF EXISTS alert_events_no_delete")
        op.execute("DROP TRIGGER IF EXISTS alert_events_no_update")


def upgrade() -> None:
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('severity', sa.String(length=8), server_default='high', nullable=False))
        batch_op.add_column(sa.Column('source', sa.String(length=8), server_default='manual', nullable=False))
        batch_op.add_column(sa.Column('blocks_feedback', sa.Boolean(), server_default=sa.true(), nullable=False))
        batch_op.create_check_constraint(batch_op.f('ck_alerts_severity'), "severity IN ('high', 'medium')")
        batch_op.create_check_constraint(batch_op.f('ck_alerts_source'), "source IN ('manual', 'auto')")

    _sqlite_triggers(create=False)
    with op.batch_alter_table('alert_events', schema=None) as batch_op:
        batch_op.add_column(sa.Column('actor_role', sa.String(length=8), nullable=True))
        batch_op.add_column(sa.Column('count', sa.Integer(), nullable=True))
        batch_op.drop_constraint(batch_op.f('ck_alert_events_event'), type_='check')
        batch_op.create_check_constraint(batch_op.f('ck_alert_events_event'), EVENTS_NEW)
        batch_op.create_check_constraint(batch_op.f('ck_alert_events_actor_role'),
                                         "actor_role IN ('pi', 'oncall', 'system')")
    _sqlite_triggers(create=True)


def downgrade() -> None:
    # Γεγονότα repeat_signal / escalated δεν σβήνονται (append-only): αν υπάρχουν, η στήλη event κρατά το νέο CHECK.
    newer = op.get_bind().execute(sa.text(
        "SELECT count(*) FROM alert_events WHERE event IN ('repeat_signal', 'escalated')")).scalar()
    _sqlite_triggers(create=False)
    with op.batch_alter_table('alert_events', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('ck_alert_events_actor_role'), type_='check')
        if not newer:
            batch_op.drop_constraint(batch_op.f('ck_alert_events_event'), type_='check')
            batch_op.create_check_constraint(batch_op.f('ck_alert_events_event'), EVENTS_OLD)
        batch_op.drop_column('count')
        batch_op.drop_column('actor_role')
    _sqlite_triggers(create=True)

    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('ck_alerts_source'), type_='check')
        batch_op.drop_constraint(batch_op.f('ck_alerts_severity'), type_='check')
        batch_op.drop_column('blocks_feedback')
        batch_op.drop_column('source')
        batch_op.drop_column('severity')
