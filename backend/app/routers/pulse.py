import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import pulse, pulse_sync
from ..pulse_match import short_title, suggest
from ..db import get_db
from ..models import Km, PulseAccount, Subject, User
from ..schemas import (PulseDisciplineOut, PulseLoginIn, PulseOut, PulsePrefsIn,
                       PulseResolveIn)
from ..security import current_user

router = APIRouter(prefix="/api/pulse", tags=["pulse"])


def _account(db: Session, user: User) -> PulseAccount:
    acc = db.get(PulseAccount, user.id)
    if not acc:
        acc = PulseAccount(user_id=user.id)
        db.add(acc)
        db.commit()
    return acc


def _out(db: Session, acc: PulseAccount) -> PulseOut:
    own = db.scalars(select(Subject).where(Subject.user_id == acc.user_id, Subject.semester_id.is_(None)).order_by(Subject.id)).all()
    kms = db.scalar(select(func.count()).select_from(Km)
                    .where(Km.user_id == acc.user_id, Km.semester_id.is_(None), Km.pulse_id != "")) or 0
    links = pulse_sync.load_links(acc)
    seen = pulse_sync.load_seen(acc)
    ids = {str(s.id) for s in own}
    by_pulse = {s.pulse_id: str(s.id) for s in own if s.pulse_id}

    def current(pid: str) -> str:
        value = links.get(pid, "")
        if value == "skip" or value in ids:
            return value
        return by_pulse.get(pid, "")

    state = {d["id"]: current(d["id"]) for d in seen}
    taken = set(state.values())
    hints = suggest([(d["id"], d["name"]) for d in seen if not state[d["id"]]],
                    [(s.id, s.name) for s in own if str(s.id) not in taken and not s.pulse_id])
    disciplines = [
        PulseDisciplineOut(
            id=d["id"], name=d["name"], short=short_title(d["name"])[:200],
            kms=int(d.get("kms") or 0), ctl=float(d.get("ctl") or 0), url=d.get("url", ""),
            link=state[d["id"]], suggest=str(hints.get(d["id"], "new")),
        )
        for d in seen
    ]
    subjects = sum(1 for s in own if s.pulse_id)
    return PulseOut(
        status=acc.status,
        need_code=acc.status == "code",
        login=acc.login,
        message=acc.message,
        auto=acc.auto,
        scores=acc.scores,
        push_changes=acc.push_changes,
        every_min=acc.every_min,
        last_sync=acc.last_sync,
        subjects=subjects,
        kms=kms,
        disciplines=disciplines,
        hidden_kms=sum(1 for key in links if key.startswith("km:")),
    )


@router.get("", response_model=PulseOut)
def status(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _out(db, _account(db, user))


@router.post("/login", response_model=PulseOut)
async def login(b: PulseLoginIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Вход в Пульс: логин и пароль, при необходимости — код с почты."""
    acc = _account(db, user)
    try:
        if b.code.strip():
            await pulse.finish_login(db, acc, b.code)
        else:
            if not b.password:
                raise HTTPException(400, "Введи пароль МИРЭА")
            await pulse.start_login(db, acc, b.login.strip(), b.password)
    except pulse.PulseError as e:
        raise HTTPException(400, str(e))
    return _out(db, acc)


@router.post("/sync")
async def sync(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Сразу забрать баллы и работы СДО из Пульса."""
    acc = _account(db, user)
    if acc.status != "ok" or not acc.session:
        raise HTTPException(400, "Сначала войди в Пульс")
    try:
        res = await pulse_sync.sync_account(db, acc)
    except pulse.PulseError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, **res}


@router.put("/prefs", response_model=PulseOut)
def prefs(b: PulsePrefsIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    acc = _account(db, user)
    acc.auto, acc.scores, acc.push_changes, acc.every_min = b.auto, b.scores, b.push_changes, b.every_min
    db.commit()
    return _out(db, acc)


@router.post("/resolve", response_model=PulseOut)
def resolve(b: PulseResolveIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Что делать с дисциплинами Пульса: связать со своей, создать новую или не трогать."""
    acc = _account(db, user)
    own = {str(s.id): s for s in db.scalars(select(Subject).where(Subject.user_id == user.id, Subject.semester_id.is_(None))).all()}
    seen = {d["id"]: d for d in pulse_sync.load_seen(acc)}
    links = pulse_sync.load_links(acc)

    chosen = [c.link for c in b.choices if c.link not in ("new", "skip")]
    if len(chosen) != len(set(chosen)):
        raise HTTPException(400, "Одну свою дисциплину можно связать только с одной из Пульса")
    for c in b.choices:
        if c.id not in seen:
            raise HTTPException(404, "Такой дисциплины в Пульсе нет, синхронизируй ещё раз")
        if c.link not in ("new", "skip") and c.link not in own:
            raise HTTPException(404, "Дисциплина не найдена")

    for c in b.choices:
        # прежняя связь этой дисциплины Пульса снимается в любом случае
        for s in own.values():
            if s.pulse_id == c.id and str(s.id) != c.link:
                s.pulse_id, s.pulse_url, s.pulse_ctl = "", "", None
        if c.link == "skip":
            links[c.id] = "skip"
            continue
        if c.link == "new":
            info = seen[c.id]
            name = c.name.strip() or short_title(info["name"])
            subject = Subject(user_id=user.id, name=name[:200])
            if info.get("kind"):
                subject.kind = info["kind"]
            db.add(subject)
            db.flush()
        else:
            subject = own[c.link]
            for pid, value in list(links.items()):  # своя дисциплина занята только один раз
                if value == c.link and pid != c.id:
                    del links[pid]
        subject.pulse_id = c.id
        links[c.id] = str(subject.id)

    acc.links = json.dumps(links, ensure_ascii=False)
    db.commit()
    return _out(db, acc)


@router.post("/restore-kms", response_model=PulseOut)
def restore_kms(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Забыть, какие работы СДО человек удалял: они вернутся при синхронизации."""
    acc = _account(db, user)
    links = {k: v for k, v in pulse_sync.load_links(acc).items() if not k.startswith("km:")}
    acc.links = json.dumps(links, ensure_ascii=False)
    db.commit()
    return _out(db, acc)


@router.post("/unlink", response_model=PulseOut)
def unlink(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Забыть вход: сессия удаляется, связанные дисциплины и КМ остаются."""
    acc = _account(db, user)
    acc.session = acc.pending = ""
    acc.status = "off"
    acc.message = ""
    acc.last_sync = None
    db.commit()
    return _out(db, acc)
