"""Лента уведомлений в приложении. Каждое push-уведомление остаётся здесь, чтобы его можно было открыть позже.

`deliver` записывает запись в ленту и отправляет push, если есть куда. Запись создаётся и тогда,
когда устройств нет или включена пауза: пауза глушит только звук, а не саму ленту.
"""
import json
from datetime import timedelta
from urllib.parse import urlencode

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import push
from .models import Inbox
from .security import utcnow

KEEP = 100  # сколько последних записей хранить у человека
DAYS = 60  # и не старше скольки дней

# куда ведёт запись: {"to": "km", "subject": 3, "km": 12}, {"to": "task", "task": 5},
# {"to": "tab", "tab": "events"}, {"to": "pulse"}, {"to": "inbox"}
Target = dict[str, str | int]


def km_target(km) -> Target:
    return {"to": "km", "subject": km.subject_id, "km": km.id}


def task_target(task) -> Target:
    return {"to": "task", "task": task.id}


def tab_target(tab: str) -> Target:
    return {"to": "tab", "tab": tab}


def target_url(target: Target | None, inbox_id: int | None = None) -> str:
    """Адрес, который откроет приложение уже на нужном экране. `n` помечает запись прочитанной."""
    query = dict(target or {})
    if inbox_id:
        query["n"] = inbox_id
    return "/?" + urlencode(query) if query else "/"


def add(db: Session, user_id: int, title: str, body: str = "", *, kind: str = "info", target: Target | None = None) -> Inbox:
    row = Inbox(user_id=user_id, title=title[:120], body=body[:2000], kind=kind[:16],
                target=json.dumps(target, ensure_ascii=False) if target else "")
    db.add(row)
    db.flush()
    keep = select(Inbox.id).where(Inbox.user_id == user_id).order_by(Inbox.id.desc()).limit(KEEP)
    db.execute(delete(Inbox).where(Inbox.user_id == user_id, Inbox.id.not_in(keep)))
    db.execute(delete(Inbox).where(Inbox.user_id == user_id, Inbox.created_at < utcnow() - timedelta(days=DAYS)))
    db.commit()
    return row


def deliver(db: Session, user_id: int, subs: list, title: str, body: str, *, tag: str, kind: str,
            target: Target | None = None, actions: list | None = None, act: dict | None = None,
            send=push.send) -> int:
    """В ленту и, если есть устройства, push. Возвращает число доставленных push."""
    row = add(db, user_id, title, body, kind=kind, target=target)
    if not subs:
        return 0
    return send(db, subs, title, body, tag=tag, url=target_url(target, row.id), actions=actions, act=act)
