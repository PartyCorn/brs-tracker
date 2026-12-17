from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import semesters
from ..db import get_db
from ..models import Km, PulseAccount, Semester, Subject, Task, User
from ..schemas import SemesterIn, SemesterOut
from ..security import current_user

router = APIRouter(prefix="/api/semesters", tags=["semesters"])


def out(sem: Semester, n: dict) -> SemesterOut:
    s, k = n.get(sem.id, (0, 0))
    return SemesterOut(id=sem.id, name=sem.name, archived_at=sem.archived_at, subjects=s, kms=k)


def owned_semester(db: Session, sem_id: int, user: User) -> Semester:
    sem = db.get(Semester, sem_id)
    if not sem or sem.user_id != user.id:
        raise HTTPException(404, "Семестр не найден")
    return sem


@router.get("", response_model=list[SemesterOut])
def listing(db: Session = Depends(get_db), user: User = Depends(current_user)):
    n = semesters.counts(db, user.id)
    rows = db.scalars(select(Semester).where(Semester.user_id == user.id).order_by(Semester.id.desc())).all()
    return [out(r, n) for r in rows]


@router.put("/{sem_id}", response_model=SemesterOut)
def rename(sem_id: int, b: SemesterIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    sem = owned_semester(db, sem_id, user)
    sem.name = b.name.strip() or sem.name
    db.commit()
    return out(sem, semesters.counts(db, user.id))


@router.delete("/{sem_id}")
def remove(sem_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.delete(owned_semester(db, sem_id, user))  # дисциплины, КМ и задачи удаляются каскадом
    db.commit()
    return {"ok": True}


@router.post("/{sem_id}/restore")
def restore(sem_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Сделать семестр текущим. Что было текущим, уходит в архив, поэтому ничего не теряется."""
    sem = owned_semester(db, sem_id, user)
    swapped = semesters.archive_current(db, user.id)
    for model in (Subject, Km, Task):
        db.execute(update(model).where(model.user_id == user.id, model.semester_id == sem.id).values(semester_id=None))
    db.delete(sem)  # пустой, строки уже перенесены
    acc = db.get(PulseAccount, user.id)
    if acc:  # сопоставление с Пульсом относилось к прежнему семестру
        acc.links = acc.last_seen = ""
    db.commit()
    return {"ok": True, "archived": swapped.id if swapped else None}
