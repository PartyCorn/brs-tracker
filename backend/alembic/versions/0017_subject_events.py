"""консультации, зачёты и экзамены у дисциплин

Вместо общей зачётной недели (таблица periods) у каждой дисциплины свои события.
У задач вместо period появляется event_id, у настроек уведомлений её параметры.

Revision ID: 0017
Revises: 0016
"""
from alembic import op
import sqlalchemy as sa

revision = "0017"
down_revision = "0016"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_table("periods")
    op.execute("ALTER TABLE tasks DROP COLUMN period")
    op.create_table(
        "subject_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("time", sa.String(5), nullable=False, server_default=""),
        sa.Column("room", sa.String(60), nullable=False, server_default=""),
        sa.Column("auto", sa.Boolean(), nullable=False, server_default="1"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_subject_events_user_id", "subject_events", ["user_id"])
    op.create_index("ix_subject_events_subject_id", "subject_events", ["subject_id"])
    # внешний ключ добавляем прямо: пересоздание таблицы каскадом удалило бы КМ и задачи
    op.execute("ALTER TABLE tasks ADD COLUMN event_id INTEGER REFERENCES subject_events (id) ON DELETE SET NULL")
    op.execute("ALTER TABLE pulse_accounts ADD COLUMN sched_far_at DATETIME")
    for name in ("ev_on", "ev_consult", "ev_credit", "ev_exam"):
        op.execute(f"ALTER TABLE notif_prefs ADD COLUMN {name} BOOLEAN NOT NULL DEFAULT 1")
    op.execute("ALTER TABLE notif_prefs ADD COLUMN ev_lead VARCHAR(20) NOT NULL DEFAULT '7,3,1,0'")


def downgrade() -> None:
    for column in ("ev_lead", "ev_credit", "ev_consult", "ev_exam", "ev_on"):
        op.execute(f"ALTER TABLE notif_prefs DROP COLUMN {column}")
    op.execute("ALTER TABLE pulse_accounts DROP COLUMN sched_far_at")
    op.execute("ALTER TABLE tasks DROP COLUMN event_id")
    op.drop_table("subject_events")
    op.create_table(
        "periods",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("credits_start", sa.Date()), sa.Column("credits_end", sa.Date()),
        sa.Column("exams_start", sa.Date()), sa.Column("exams_end", sa.Date()),
        sa.Column("credits_manual", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("exams_manual", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.execute("ALTER TABLE tasks ADD COLUMN period VARCHAR(8) NOT NULL DEFAULT ''")
