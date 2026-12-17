from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Inbox, User
from ..schemas import InboxListOut, InboxReadIn
from ..security import current_user

router = APIRouter(prefix="/api/inbox", tags=["inbox"])


@router.get("", response_model=InboxListOut)
def items(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = db.scalars(select(Inbox).where(Inbox.user_id == user.id).order_by(Inbox.id.desc()).limit(100)).all()
    unread = db.scalar(select(func.count()).select_from(Inbox).where(Inbox.user_id == user.id, Inbox.read.is_(False))) or 0
    return {"items": rows, "unread": unread}


@router.post("/read")
def mark_read(b: InboxReadIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = update(Inbox).where(Inbox.user_id == user.id).values(read=True)
    if not b.all:
        q = q.where(Inbox.id.in_(b.ids))
    db.execute(q)
    db.commit()
    return {"ok": True}


@router.delete("")
def clear(db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.execute(delete(Inbox).where(Inbox.user_id == user.id))
    db.commit()
    return {"ok": True}


@router.delete("/{item_id}")
def remove(item_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = db.get(Inbox, item_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Не найдено")
    db.delete(row)
    db.commit()
    return {"ok": True}
