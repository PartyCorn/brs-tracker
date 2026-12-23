"""События дисциплин: задачи идут за датой события, а старые события сами уходят."""
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .models import SubjectEvent, Task

KEEP_DAYS = 30  # сколько хранить прошедшее событие; в интерфейсе оно скрывается раньше


def shift_tasks(db: Session, event_id: int, old: date, new: date) -> None:
    """Задачи, привязанные к событию, переезжают вместе с ним, если их срок стоял на его дне."""
    if old == new:
        return
    for task in db.scalars(select(Task).where(Task.event_id == event_id)).all():
        if task.deadline == old:
            task.deadline = new
        if task.start == old:
            task.start = new


def prune(db: Session, today: date) -> int:
    """Прошедшее больше месяца назад удаляем: в новом семестре старых зачётов и экзаменов быть не должно."""
    res = db.execute(delete(SubjectEvent).where(SubjectEvent.day < today - timedelta(days=KEEP_DAYS)))
    db.commit()
    return res.rowcount or 0
