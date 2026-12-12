"""прибираем после первой версии синхронизации: короткие названия и порядок КМ

Revision ID: 0013
Revises: 0012
"""
import json

from alembic import op
import sqlalchemy as sa

from app.pulse_match import natural_key, short_title

revision = "0013"
down_revision = "0012"
branch_labels = depends_on = None


def upgrade() -> None:
    db = op.get_bind()
    # названия, которые перенесены из Пульса как есть, делаем короткими (свои правки не трогаем)
    for user_id, seen in db.execute(sa.text("SELECT user_id, last_seen FROM pulse_accounts")).fetchall():
        for entry in json.loads(seen or "[]"):
            full = entry.get("name", "")
            db.execute(
                sa.text("UPDATE subjects SET name = :short WHERE user_id = :u AND pulse_id = :p AND name = :full"),
                {"short": short_title(full)[:200], "u": user_id, "p": entry.get("id"), "full": full[:200]},
            )
    # где все КМ пришли из Пульса, расставляем по алфавиту; ручной порядок не меняем
    subjects: dict[int, list] = {}
    for km_id, subject_id, title, pulse_id in db.execute(sa.text("SELECT id, subject_id, title, pulse_id FROM kms")):
        subjects.setdefault(subject_id, []).append((km_id, title, pulse_id))
    for rows in subjects.values():
        if all(pulse_id for _, _, pulse_id in rows):
            for pos, (km_id, _, _) in enumerate(sorted(rows, key=lambda r: natural_key(r[1]))):
                db.execute(sa.text("UPDATE kms SET pos = :pos WHERE id = :id"), {"pos": pos, "id": km_id})


def downgrade() -> None:
    pass  # прежние названия и порядок не восстанавливаем
