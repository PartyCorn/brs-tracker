"""архив прошлых семестров

У дисциплин, КМ и задач появляется semester_id. Пусто значит «текущий семестр»,
поэтому все уже заведённые данные остаются текущими.

Revision ID: 0015
Revises: 0014
"""
from alembic import op
import sqlalchemy as sa

revision = "0015"
down_revision = "0014"
branch_labels = depends_on = None

TABLES = ("subjects", "kms", "tasks")


def upgrade() -> None:
    op.create_table(
        "semesters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("archived_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_semesters_user_id", "semesters", ["user_id"])
    sqlite = op.get_bind().dialect.name == "sqlite"
    for table in TABLES:
        if sqlite:
            # batch-режим пересоздаёт таблицу, а вместе с ней каскадом пропали бы КМ и задачи,
            # поэтому колонку со ссылкой добавляем прямо: SQLite это разрешает при значении по умолчанию NULL
            op.execute(f"ALTER TABLE {table} ADD COLUMN semester_id INTEGER REFERENCES semesters (id) ON DELETE CASCADE")
        else:
            op.add_column(table, sa.Column("semester_id", sa.Integer(), nullable=True))
            op.create_foreign_key(f"fk_{table}_semester", table, "semesters", ["semester_id"], ["id"], ondelete="CASCADE")
        op.create_index(f"ix_{table}_semester_id", table, ["semester_id"])


def downgrade() -> None:
    for table in TABLES:
        op.drop_index(f"ix_{table}_semester_id", table_name=table)
        with op.batch_alter_table(table) as b:
            b.drop_column("semester_id")
    op.drop_table("semesters")
