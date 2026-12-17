"""Архив семестров. Текущий семестр это записи с пустым semester_id."""
from datetime import date

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .models import Km, Semester, Subject, Task


def semester_name(today: date) -> str:
    """«Осенний семестр 2026/27»: с августа по середину февраля осень, дальше весна."""
    autumn = today.month >= 8 or today.month == 1 or (today.month == 2 and today.day <= 15)  # сессия до середины февраля
    start = today.year if today.month >= 8 else today.year - 1
    return f"{'Осенний' if autumn else 'Весенний'} семестр {start}/{(start + 1) % 100:02d}"


def archive_current(db: Session, user_id: int, today: date | None = None) -> Semester | None:
    """Переносит текущие дисциплины, КМ и задачи в новый архивный семестр. Пусто: ничего не делает."""
    if not db.scalar(select(Subject.id).where(Subject.user_id == user_id, Subject.semester_id.is_(None)).limit(1)) and \
            not db.scalar(select(Task.id).where(Task.user_id == user_id, Task.semester_id.is_(None)).limit(1)):
        return None
    base = semester_name(today or date.today())
    taken = set(db.scalars(select(Semester.name).where(Semester.user_id == user_id)))
    name, n = base, 1
    while name in taken:
        n += 1
        name = f"{base} ({n})"
    sem = Semester(user_id=user_id, name=name)
    db.add(sem)
    db.flush()
    for model in (Subject, Km, Task):
        db.execute(update(model).where(model.user_id == user_id, model.semester_id.is_(None)).values(semester_id=sem.id))
    return sem


def counts(db: Session, user_id: int) -> dict[int, tuple[int, int]]:
    """{id семестра: (дисциплин, КМ)}"""
    subjects = dict(db.execute(select(Subject.semester_id, func.count()).where(Subject.user_id == user_id, Subject.semester_id.is_not(None)).group_by(Subject.semester_id)).all())
    kms = dict(db.execute(select(Km.semester_id, func.count()).where(Km.user_id == user_id, Km.semester_id.is_not(None)).group_by(Km.semester_id)).all())
    return {sid: (subjects.get(sid, 0), kms.get(sid, 0)) for sid in set(subjects) | set(kms)}
