"""расписание из Пульса, зачётная неделя и сессия

У задач появляется period (зачёты или сессия), у КМ deadline_auto (срок поставлен по
расписанию), у подключения к Пульсу хранится расписание, а зачётная неделя и сессия
получают свою таблицу.

Revision ID: 0016
Revises: 0015
"""
from alembic import op
import sqlalchemy as sa

revision = "0016"
down_revision = "0015"
branch_labels = depends_on = None


def upgrade() -> None:
    # колонки добавляем прямо, а не через batch: пересоздание таблицы каскадом удалило бы связанные записи
    op.execute("ALTER TABLE tasks ADD COLUMN period VARCHAR(8) NOT NULL DEFAULT ''")
    op.execute("ALTER TABLE kms ADD COLUMN deadline_auto BOOLEAN NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE pulse_accounts ADD COLUMN schedule TEXT NOT NULL DEFAULT ''")
    op.execute("ALTER TABLE pulse_accounts ADD COLUMN sched_at DATETIME")
    op.create_table(
        "periods",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("credits_start", sa.Date()),
        sa.Column("credits_end", sa.Date()),
        sa.Column("exams_start", sa.Date()),
        sa.Column("exams_end", sa.Date()),
        sa.Column("credits_manual", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("exams_manual", sa.Boolean(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("periods")
    for table, column in (("pulse_accounts", "sched_at"), ("pulse_accounts", "schedule"), ("kms", "deadline_auto"), ("tasks", "period")):
        with op.batch_alter_table(table) as b:
            b.drop_column(column)
