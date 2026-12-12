import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Km, PulseAccount, Subject, Task, User
from ..schemas import DataOut, KmIn, KmOut, OrderIn, SubjectIn, SubjectOut, TaskIn, TaskOut
from ..security import current_user

router = APIRouter(prefix="/api", tags=["data"])


def owned(db: Session, model, obj_id: int | None, user: User):
    """Объект пользователя или 404."""
    obj = db.get(model, obj_id) if obj_id is not None else None
    if not obj or obj.user_id != user.id:
        raise HTTPException(404, "Не найдено")
    return obj


def apply(obj, body) -> None:
    for k, v in body.model_dump().items():
        setattr(obj, k, v)


@router.get("/data", response_model=DataOut)
def get_data(db: Session = Depends(get_db), user: User = Depends(current_user)):
    def rows(m):
        return db.scalars(select(m).where(m.user_id == user.id).order_by(m.id)).all()
    return {"subjects": rows(Subject), "kms": rows(Km), "tasks": rows(Task)}


@router.post("/reset")
def reset(db: Session = Depends(get_db), user: User = Depends(current_user)):
    for m in (Task, Km, Subject):
        db.execute(delete(m).where(m.user_id == user.id))
    acc = db.get(PulseAccount, user.id)
    if acc:  # новый семестр: сопоставление выбираем заново
        acc.links = acc.last_seen = ""
    db.commit()
    return {"ok": True}


def forget_in_pulse(db: Session, user: User, key: str) -> None:
    """Удалённое человеком Пульс не должен молча создать заново."""
    acc = db.get(PulseAccount, user.id)
    if acc:
        links = json.loads(acc.links) if acc.links else {}
        links[key] = "skip"
        acc.links = json.dumps(links, ensure_ascii=False)


# дисциплины
@router.post("/subjects", response_model=SubjectOut)
def subject_create(b: SubjectIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = Subject(user_id=user.id, **b.model_dump())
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
    if obj.pulse_id:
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
    owned(db, Subject, b.subject_id, user)
    obj = Km(user_id=user.id, **b.model_dump())
    db.add(obj)
    obj.wait_since = (obj.wait_since or date.today()) if b.status == "wait" else None
    db.commit()
    return obj


@router.put("/kms/{obj_id}", response_model=KmOut)
def km_update(obj_id: int, b: KmIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = owned(db, Km, obj_id, user)
    owned(db, Subject, b.subject_id, user)
    apply(obj, b)
    obj.wait_since = (obj.wait_since or date.today()) if b.status == "wait" else None
    db.commit()
    return obj


@router.delete("/kms/{obj_id}")
def km_delete(obj_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = owned(db, Km, obj_id, user)
    if obj.pulse_id:
        forget_in_pulse(db, user, "km:" + obj.pulse_id)
    db.delete(obj)  # km_id у задач станет NULL
    db.commit()
    return {"ok": True}


# задачи
def check_links(db: Session, b: TaskIn, user: User) -> None:
    if b.subject_id is not None:
        owned(db, Subject, b.subject_id, user)
    if b.km_id is not None:
        owned(db, Km, b.km_id, user)


@router.post("/tasks", response_model=TaskOut)
def task_create(b: TaskIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    check_links(db, b, user)
    obj = Task(user_id=user.id, **b.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.put("/tasks/{obj_id}", response_model=TaskOut)
def task_update(obj_id: int, b: TaskIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    obj = owned(db, Task, obj_id, user)
    check_links(db, b, user)
    apply(obj, b)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/tasks/{obj_id}")
def task_delete(obj_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.delete(owned(db, Task, obj_id, user))
    db.commit()
    return {"ok": True}
