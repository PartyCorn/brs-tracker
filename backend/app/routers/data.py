import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import semesters
from ..db import get_db
from ..models import Km, PulseAccount, Semester, Subject, Task, User
from ..schemas import DataOut, KmIn, KmOut, OrderIn, SubjectIn, SubjectOut, TaskIn, TaskOut
from ..security import current_user

router = APIRouter(prefix="/api", tags=["data"])


def owned(db: Session, model, obj_id: int | None, user: User):
    """Объект пользователя или 404."""
    obj = db.get(model, obj_id) if obj_id is not None else None
    if not obj or obj.user_id != user.id:
        raise HTTPException(404, "Не найдено")
    return obj


def pick_semester(db: Session, sem: int | None, user: User) -> int | None:
    """Семестр из ?sem=: пусто значит текущий, чужой или несуществующий это 404."""
    if sem is None:
        return None
    s = db.get(Semester, sem)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Семестр не найден")
    return s.id


def apply(obj, body) -> None:
    for k, v in body.model_dump().items():
        setattr(obj, k, v)


@router.get("/data", response_model=DataOut)
def get_data(sem: int | None = Query(None), db: Session = Depends(get_db), user: User = Depends(current_user)):
    sem = pick_semester(db, sem, user)

    def rows(m):
        return db.scalars(select(m).where(m.user_id == user.id, m.semester_id == sem if sem else m.semester_id.is_(None)).order_by(m.id)).all()
    return {"subjects": rows(Subject), "kms": rows(Km), "tasks": rows(Task)}


@router.post("/reset")
def reset(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Новый семестр: текущее уходит в архив, список становится пустым."""
    sem = semesters.archive_current(db, user.id)
    acc = db.get(PulseAccount, user.id)
    if acc:  # новый семестр: сопоставление выбираем заново
        acc.links = acc.last_seen = ""
    db.commit()
    return {"ok": True, "semester": sem.id if sem else None}


def forget_in_pulse(db: Session, user: User, key: str) -> None:
    """Удалённое человеком Пульс не должен молча создать заново."""
    acc = db.get(PulseAccount, user.id)
    if acc:
        links = json.loads(acc.links) if acc.links else {}
        links[key] = "skip"
        acc.links = json.dumps(links, ensure_ascii=False)


# дисциплины
@router.post("/subjects", response_model=SubjectOut)
def subject_create(b: SubjectIn, sem: int | None = Query(None), db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = Subject(user_id=user.id, semester_id=pick_semester(db, sem, user), **b.model_dump())
    db.add(obj)
    db.commit()
    return obj


@router.put("/subjects/{obj_id}", response_model=SubjectOut)
def subject_update(obj_id: int, b: SubjectIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = owned(db, Subject, obj_id, user)
    apply(obj, b)
    db.commit()
    return obj


@router.delete("/subjects/{obj_id}")
def subject_delete(obj_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = owned(db, Subject, obj_id, user)
    if obj.pulse_id and obj.semester_id is None:  # про архив Пульс не спрашиваем
        forget_in_pulse(db, user, obj.pulse_id)
    db.delete(obj)  # КМ и задачи удалятся каскадом
    db.commit()
    return {"ok": True}


# контрольные мероприятия
@router.put("/kms/order")
def km_order(b: OrderIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    for pos, km_id in enumerate(b.ids):
        owned(db, Km, km_id, user).pos = pos
    db.commit()
    return {"ok": True}


@router.post("/kms", response_model=KmOut)
def km_create(b: KmIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    subject = owned(db, Subject, b.subject_id, user)
    obj = Km(user_id=user.id, semester_id=subject.semester_id, **b.model_dump())
    db.add(obj)
    obj.wait_since = (obj.wait_since or date.today()) if b.status == "wait" else None
    db.commit()
    return obj


@router.put("/kms/{obj_id}", response_model=KmOut)
def km_update(obj_id: int, b: KmIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = owned(db, Km, obj_id, user)
    subject = owned(db, Subject, b.subject_id, user)
    if subject.semester_id != obj.semester_id:
        raise HTTPException(400, "КМ нельзя перенести в дисциплину другого семестра")
    apply(obj, b)
    obj.wait_since = (obj.wait_since or date.today()) if b.status == "wait" else None
    db.commit()
    return obj


@router.delete("/kms/{obj_id}")
def km_delete(obj_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = owned(db, Km, obj_id, user)
    if obj.pulse_id and obj.semester_id is None:
        forget_in_pulse(db, user, "km:" + obj.pulse_id)
    db.delete(obj)  # km_id у задач станет NULL
    db.commit()
    return {"ok": True}


# задачи
def check_links(db: Session, b: TaskIn, user: User) -> list[int | None]:
    """Дисциплина и КМ задачи должны быть из одного семестра. Возвращает их семестры."""
    found = []
    if b.subject_id is not None:
        found.append(owned(db, Subject, b.subject_id, user).semester_id)
    if b.km_id is not None:
        found.append(owned(db, Km, b.km_id, user).semester_id)
    if len(set(found)) > 1:
        raise HTTPException(400, "Дисциплина и КМ из разных семестров")
    return found


@router.post("/tasks", response_model=TaskOut)
def task_create(b: TaskIn, sem: int | None = Query(None), db: Session = Depends(get_db), user: User = Depends(current_user)):
    found = check_links(db, b, user)
    semester = found[0] if found else pick_semester(db, sem, user)
    obj = Task(user_id=user.id, semester_id=semester, **b.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.put("/tasks/{obj_id}", response_model=TaskOut)
def task_update(obj_id: int, b: TaskIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = owned(db, Task, obj_id, user)
    if any(x != obj.semester_id for x in check_links(db, b, user)):
        raise HTTPException(400, "Задачу нельзя привязать к другому семестру")
    apply(obj, b)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/tasks/{obj_id}")
def task_delete(obj_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.delete(owned(db, Task, obj_id, user))
    db.commit()
    return {"ok": True}
