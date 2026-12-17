"""help messages, alert reads

Απόφαση 2026-12-14 (docs/decisions/2026-12-13_admin_console.txt, σημείο 9):
- help_messages: μήνυμα του παιδιού προς την ερευνητική ομάδα, μόνο μετά από μήνυμα υποστήριξης (help token)·
- alert_reads: αναγνωσμένο / μη αναγνωσμένο ανά λογαριασμό κονσόλας·
- νέο γεγονός alert_events «help_message» και νέο είδος email «help_message». Το alert_events μένει append-only
  (στο SQLite ο πίνακας ξαναχτίζεται: οι triggers της 004 σβήνονται πριν και ξαναμπαίνουν μετά, όπως στη 010).

Revision ID: 012
Revises: 011
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '012'
down_revision: Union[str, None] = '011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

EVENTS_011 = "event IN ('created', 'status_changed', 'note_updated', 'repeat_signal', 'escalated')"
EVENTS_012 = "event IN ('created', 'status_changed', 'note_updated', 'repeat_signal', 'escalated', 'help_message')"
KINDS_011 = "kind IN ('new', 'reminder', 'daily_summary')"
KINDS_012 = "kind IN ('new', 'reminder', 'daily_summary', 'help_message')"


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
    op.create_table('help_messages',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('alert_id', sa.Uuid(), nullable=False),
    sa.Column('token_jti', sa.String(length=32), nullable=False),
    sa.Column('text', sa.String(length=500), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['alert_id'], ['alerts.id'], name=op.f('fk_help_messages_alert_id_alerts')),
    sa.ForeignKeyConstraint(['participant_id'], ['participants.id'], name=op.f('fk_help_messages_participant_id_participants')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_help_messages')),
    sa.UniqueConstraint('token_jti', name=op.f('uq_help_messages_token_jti'))
    )
    with op.batch_alter_table('help_messages', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_help_messages_alert_id'), ['alert_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_help_messages_participant_id'), ['participant_id'], unique=False)

    op.create_table('alert_reads',
    sa.Column('alert_id', sa.Uuid(), nullable=False),
    sa.Column('staff_id', sa.Uuid(), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['alert_id'], ['alerts.id'], name=op.f('fk_alert_reads_alert_id_alerts')),
    sa.ForeignKeyConstraint(['staff_id'], ['staff.id'], name=op.f('fk_alert_reads_staff_id_staff')),
    sa.PrimaryKeyConstraint('alert_id', 'staff_id', name=op.f('pk_alert_reads'))
    )

    _sqlite_triggers(create=False)
    with op.batch_alter_table('alert_events', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('ck_alert_events_event'), type_='check')
        batch_op.create_check_constraint(batch_op.f('ck_alert_events_event'), EVENTS_012)
    _sqlite_triggers(create=True)
    with op.batch_alter_table('alert_notifications', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('ck_alert_notifications_kind'), type_='check')
        batch_op.create_check_constraint(batch_op.f('ck_alert_notifications_kind'), KINDS_012)


def downgrade() -> None:
    # Γεγονότα help_message δεν σβήνονται (append-only): αν υπάρχουν, η στήλη event κρατά το νέο CHECK.
    bind = op.get_bind()
    newer = bind.execute(sa.text("SELECT count(*) FROM alert_events WHERE event = 'help_message'")).scalar()
    op.execute("DELETE FROM alert_notifications WHERE kind = 'help_message'")
    with op.batch_alter_table('alert_notifications', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('ck_alert_notifications_kind'), type_='check')
        batch_op.create_check_constraint(batch_op.f('ck_alert_notifications_kind'), KINDS_011)
    if not newer:
        _sqlite_triggers(create=False)
        with op.batch_alter_table('alert_events', schema=None) as batch_op:
            batch_op.drop_constraint(batch_op.f('ck_alert_events_event'), type_='check')
            batch_op.create_check_constraint(batch_op.f('ck_alert_events_event'), EVENTS_011)
        _sqlite_triggers(create=True)
    op.drop_table('alert_reads')
    with op.batch_alter_table('help_messages', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_help_messages_participant_id'))
        batch_op.drop_index(batch_op.f('ix_help_messages_alert_id'))
    op.drop_table('help_messages')
