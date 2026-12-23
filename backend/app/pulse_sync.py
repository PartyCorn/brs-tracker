"""Переносит данные Пульса в базу и шлёт push, когда появляется оценка.

Дисциплина Пульса синхронизируется, только когда человек решил, что с ней делать:
связать со своей, создать новую или не трогать (PulseAccount.links). Работы СДО
редактируют уже заведённые КМ (по связи, названию и баллам), новые добавляются по алфавиту.
"""
import asyncio
import json
import logging
import threading
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import inbox, pulse, push, schedule, subject_events
from .db import SessionLocal
from .models import Km, NotifPrefs, PulseAccount, PushSub, Subject, SubjectEvent, Task
from .pulse_match import match_kms, natural_key, plain_text, same_work
from .security import utcnow

log = logging.getLogger("brs.pulse.sync")
_lock = threading.Lock()  # один запрос на синхронизацию за раз: и фоновый, и ручной


def load_links(account: PulseAccount) -> dict:
    """{id дисциплины: "id своей" | "skip", "km:<модуль СДО>": "skip"}"""
    return json.loads(account.links) if account.links else {}


def load_seen(account: PulseAccount) -> list[dict]:
    return json.loads(account.last_seen) if account.last_seen else []


def _pts(value: float | None) -> str:
    if value is None:
        return "–"
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def short_grader(name: str) -> str:
    """«Иванов Иван Иванович» → «Иванов И.И.», как в Пульсе показывать неудобно."""
    words = (name or "").split()
    if len(words) < 2:
        return name
    initials = [w if "." in w else w[0].upper() + "." for w in words[1:3]]
    return " ".join([words[0], *initials])


def fill_km(km: Km, pk: pulse.PulseKm, today: date) -> None:
    """Одна работа СДО → поля КМ: баллы, срок, проверка."""
    km.pulse_id = pk.module_id
    if pk.url:
        km.pulse_url = pk.url
    if pk.max_points and pk.max_points > 0:
        km.max_points = round(pk.max_points, 2)
    if pk.due:
        single = not km.window_start or km.window_start == km.window_end
        km.window_end = pk.due
        # одна дата срока значит один день: подтягиваем и начало окна
        if single or km.window_start > pk.due:
            km.window_start = pk.due
    if pk.grader:
        km.grader = pk.grader[:120]
    if pk.checked_at:
        km.checked_at = pk.checked_at
    if pk.feedback:
        km.feedback = plain_text(pk.feedback)[:4000]
    if pk.got is not None:
        km.got = round(pk.got, 2)
        km.status = "done"
        km.wait_since = None
    elif pk.submitted:
        if km.status in ("open", "missed"):  # сдано, но оценки ещё нет
            km.status = "wait"
            km.wait_since = km.wait_since or today


def _task_dates(km: Km) -> tuple:
    return (km.deadline, km.deadline) if km.deadline else (km.window_start, km.window_end)


def _sync_tasks(db: Session, km: Km, old_status: str, old_dates: tuple) -> None:
    """Задачи, привязанные к КМ, идут за её сроком и сдачей — как при правке в приложении."""
    for task in db.scalars(select(Task).where(Task.km_id == km.id)).all():
        if (task.start, task.deadline) == old_dates:
            task.start, task.deadline = _task_dates(km)
        if km.status != old_status and km.status in ("done", "wait"):
            task.done = True


def _untouched(db: Session, km: Km) -> bool:
    """КМ, в которую человек ничего своего не добавил: её можно слить без потерь."""
    return (not km.deadline and not km.min_points and km.counts and not km.retake
            and db.scalar(select(Task.id).where(Task.km_id == km.id).limit(1)) is None)


def _sync_kms(db: Session, uid: int, subject: Subject, works: list, links: dict) -> tuple[list, int, int, int]:
    """Работы СДО одной дисциплины → КМ. Возвращает (пары КМ/прежняя оценка, новых, обновлено, слито)."""
    works = [pk for pk in works if links.get("km:" + pk.module_id) != "skip"]
    everything = db.scalars(select(Km).where(Km.user_id == uid, Km.semester_id.is_(None)).order_by(Km.pos, Km.id)).all()
    linked = {k.pulse_id: k for k in everything if k.pulse_id}
    own = [k for k in everything if k.subject_id == subject.id and not k.pulse_id]
    last_pos = max((k.pos for k in everything if k.subject_id == subject.id), default=-1)

    pairs: dict[int, Km] = {}
    merged = 0
    moved: dict[int, Km] = {}  # связь осталась в другой дисциплине: человек пересвязал
    for i, pk in enumerate(works):
        km = linked.get(pk.module_id)
        if km is None:
            continue
        if km.subject_id != subject.id:
            moved[i] = km
            continue
        # раньше Пульс мог добавить вторую КМ рядом с заведённой руками — сливаем
        twin = next((k for k in own if same_work(k, km)), None)
        if twin is not None and _untouched(db, km):
            own.remove(twin)
            db.delete(km)
            pairs[i] = twin
            merged += 1
        else:
            pairs[i] = km

    free = [i for i in range(len(works)) if i not in pairs]
    for j, km in match_kms(own, [works[i] for i in free]).items():
        i = free[j]
        pairs[i] = km
        old = moved.pop(i, None)
        if old is not None:
            km.deadline = km.deadline or old.deadline
            km.min_points = km.min_points or old.min_points
            for task in db.scalars(select(Task).where(Task.km_id == old.id)).all():
                task.km_id, task.subject_id = km.id, subject.id
            db.delete(old)
    for i, km in moved.items():
        last_pos += 1
        km.subject_id, km.pos = subject.id, last_pos
        for task in db.scalars(select(Task).where(Task.km_id == km.id)).all():
            task.subject_id = subject.id
        pairs[i] = km

    today = date.today()
    touched = []
    for i, km in pairs.items():
        old_got, old_status, old_dates = km.got, km.status, _task_dates(km)
        if km.status == "wait":
            old_got = None  # в got у КМ на проверке лежит только ожидаемый балл
        fill_km(km, works[i], today)
        _sync_tasks(db, km, old_status, old_dates)
        touched.append((km, old_got))

    fresh = sorted((pk for i, pk in enumerate(works) if i not in pairs), key=lambda pk: natural_key(pk.title))
    for pk in fresh:
        last_pos += 1
        km = Km(user_id=uid, subject_id=subject.id, title=pk.title[:200], pos=last_pos, status="open", counts=True)
        db.add(km)
        fill_km(km, pk, today)
        db.flush()
        touched.append((km, None))
    db.flush()
    return touched, len(fresh), len(pairs), merged


def class_deadlines(db: Session, uid: int, subject: Subject, names: list[str], lessons: list, today: date) -> int:
    """Срок «хочу сдать» у работ СДО: день, когда у дисциплины пара, а не конец окна сдачи.

    Своё значение человека не трогаем: меняем только пустое и то, что раньше поставили мы.
    """
    days = schedule.class_days(lessons, names)
    if not days:
        return 0
    fetched_until = schedule.horizon_end(today)
    kms = db.scalars(select(Km).where(
        Km.user_id == uid, Km.semester_id.is_(None), Km.subject_id == subject.id,
        Km.pulse_id != "", Km.status == "open", Km.window_end.is_not(None), Km.window_end >= today)).all()
    changed = 0
    for km in kms:
        if km.deadline and not km.deadline_auto:
            continue
        day = schedule.class_day_before(days, km.window_end, today, fetched_until)
        if day is None or day == km.deadline:
            continue
        old = _task_dates(km)
        km.deadline, km.deadline_auto = day, True
        _sync_tasks(db, km, km.status, old)
        changed += 1
    return changed


EVENT_NAMES = {"consult": "Консультация", "credit": "Зачёт", "course": "Курсовая", "exam": "Экзамен"}


def sync_events(db: Session, uid: int, subject: Subject, names: list[str], lessons: list, today: date) -> list[tuple[SubjectEvent, date | None]]:
    """Консультация, зачёт и экзамен дисциплины по расписанию. Возвращает события, у которых дата изменилась.

    Правленное человеком не трогаем. Второй пары (date, None) в ответе нет: новые события не шумят.
    """
    moved = []
    mine = db.scalars(select(SubjectEvent).where(SubjectEvent.subject_id == subject.id)).all()
    manual = {e.kind for e in mine if not e.auto}  # если человек сам задал событие этого вида, расписание его не дублирует
    have = {e.kind: e for e in mine if e.auto}
    for kind in EVENT_NAMES:
        found = schedule.pick_event(lessons, names, kind, today)
        ev = have.get(kind)
        if found is None or kind in manual:
            continue
        if ev is None:
            db.add(SubjectEvent(user_id=uid, subject_id=subject.id, kind=kind, day=found.day, time=found.time, auto=True))
        elif (ev.day, ev.time) != (found.day, found.time):
            if ev.day != found.day:
                if ev.day >= today:  # перенесли на другой день
                    moved.append((ev, ev.day))
                subject_events.shift_tasks(db, ev.id, ev.day, found.day)
            ev.day, ev.time = found.day, found.time
    return moved


def notify_moved(db: Session, uid: int, moved: list, subjects: dict, send=push.send, push_on: bool = True) -> int:
    """«Экзамен перенесли»: ради такого уведомления события и стоит хранить."""
    sent = 0
    for ev, was in moved:
        name = subjects.get(ev.subject_id, "")
        when = ev.day.strftime("%d.%m") + (f" {ev.time}" if ev.time else "")
        sent += inbox.deliver(db, uid, _subscribers(db, uid) if push_on else [], f"{EVENT_NAMES[ev.kind]} перенесён",
                              f"{name}: было {was.strftime('%d.%m')}, теперь {when}",
                              tag=f"event-{ev.id}", kind="event", target=inbox.tab_target("events"), send=send)
    return sent


def apply(db: Session, account: PulseAccount, data: pulse.PulseData, *, send=push.send) -> dict:
    """Вносит данные Пульса в базу и возвращает, что изменилось."""
    uid = account.user_id
    subjects = db.scalars(select(Subject).where(Subject.user_id == uid, Subject.semester_id.is_(None))).all()
    by_id = {str(s.id): s for s in subjects}
    by_pulse = {s.pulse_id: s for s in subjects if s.pulse_id}
    links = load_links(account)
    seen_before = {e["id"]: e for e in load_seen(account)}

    new_kms = updated_kms = merged = skipped = 0
    pending: list[str] = []
    synced: set[str] = set()
    synced_subjects: list[tuple[Subject, list[str]]] = []
    changed: list[tuple[Km, float | None]] = []
    for ps in data.subjects:
        pid = ps.discipline_id
        decision = str(links.get(pid, ""))
        if decision == "skip":
            skipped += 1
            if pid in by_pulse:
                by_pulse[pid].pulse_id = ""
            continue
        subject = by_id.get(decision) or by_pulse.get(pid)
        if subject is None:  # человек ещё не решил: ничего не создаём
            pending.append(pid)
            continue
        for other in subjects:
            if other is not subject and other.pulse_id == pid:
                other.pulse_id, other.pulse_url, other.pulse_ctl = "", "", None
        links[pid] = str(subject.id)
        synced.add(pid)
        subject.pulse_id = pid
        if ps.kind:  # экзамен или зачёт: Пульс знает точнее, чем значение по умолчанию
            subject.kind = ps.kind
        subject.pulse_ctl = round(ps.ctl, 2)
        if ps.url:
            subject.pulse_url = ps.url
        if account.scores:  # баллы дисциплины можно оставить ручными
            subject.att = round(ps.att, 2)
            subject.ach = round(ps.ach, 2)
            subject.exam_bonus = round(ps.bonus, 2)
            if ps.exam > 0:  # ноль значит «экзамен ещё не сдан», а не «ноль баллов»
                subject.exam = round(ps.exam, 2)
        touched, added, updated, joined = _sync_kms(db, uid, subject, ps.kms, links)
        synced_subjects.append((subject, [ps.name, subject.name]))
        new_kms += added
        updated_kms += updated
        merged += joined
        # первый перенос дисциплины — не новость, уведомляем только о том, что изменилось потом
        if pid in seen_before and seen_before[pid].get("synced", True):
            changed += [(km, old) for km, old in touched if km.got is not None and km.got != old]

    moved: list = []
    # расписание: консультации, зачёты, экзамены, сессия и срок в день пары; сбой тут не должен ломать перенос баллов
    try:
        today = datetime.now(schedule.MZ).date()
        if data.lessons is not None:
            account.schedule = schedule.dump(data.lessons)
        lessons = schedule.load(account.schedule)
        if lessons:
            for subject, names in synced_subjects:
                moved += sync_events(db, uid, subject, names, lessons, today)
                class_deadlines(db, uid, subject, names, lessons, today)
    except Exception:
        log.exception("Пульс: расписание не применилось")
    account.links = json.dumps(links, ensure_ascii=False)
    # что видел Пульс в этот раз — по этому списку работает сопоставление в настройках
    account.last_seen = json.dumps(
        [{"id": ps.discipline_id, "name": ps.name, "kms": len(ps.kms), "kind": ps.kind,
          "ctl": round(ps.ctl, 2), "url": ps.url, "synced": ps.discipline_id in synced} for ps in data.subjects],
        ensure_ascii=False,
    )
    db.commit()
    sent = 0
    if moved and account.last_sync is not None:
        sent += notify_moved(db, uid, moved, {x.id: x.name for x in subjects}, send, account.push_changes)
    if account.last_sync is not None:  # лента ведётся всегда, push только если не выключен
        if changed:
            sent += notify(db, uid, changed, send, push_on=account.push_changes)
        appeared = [p for p in pending if p not in seen_before]
        if appeared:
            sent += notify_pending(db, uid, len(appeared), send, push_on=account.push_changes)
    account.last_sync = utcnow()
    account.status = "ok"
    account.message = ""
    account.student_id = data.student_id or account.student_id
    if data.cookies:  # pymirea мог обновить cookie — сохраняем, чтобы сессия не слетала
        account.session = pulse.encrypt(db, data.cookies)
    db.commit()
    log.info("Пульс: %s дисциплин (%s пропущено, %s ждут выбора), КМ: %s новых, %s обновлено, %s слито, оценок: %s",
             len(data.subjects), skipped, len(pending), new_kms, updated_kms, merged, len(changed))
    return {"subjects": len(data.subjects), "pending": len(pending), "kms": new_kms,
            "updated_kms": updated_kms, "merged": merged, "changes": len(changed), "sent": sent}


def _subscribers(db: Session, uid: int) -> list:
    """Куда слать push; пауза уведомлений действует и сюда."""
    prefs = db.get(NotifPrefs, uid)
    if prefs and prefs.mute_until and prefs.mute_until > utcnow():
        return []
    return db.scalars(select(PushSub).where(PushSub.user_id == uid)).all()


def notify_pending(db: Session, uid: int, count: int, send=push.send, push_on: bool = True) -> int:
    subs = _subscribers(db, uid) if push_on else []
    return inbox.deliver(db, uid, subs, "Новые дисциплины в Пульсе",
                         f"Выбери, что с ними делать: {count}. Настройки → Пульс МИРЭА",
                         tag="pulse-new", kind="pulse", target={"to": "pulse"}, send=send)


def notify(db: Session, uid: int, changed: list[tuple[Km, float | None]], send=push.send, push_on: bool = True) -> int:
    """Об изменении оценки: у каждой работы своя запись в ленте, push один."""
    subs = _subscribers(db, uid) if push_on else []

    def line(km: Km, old: float | None) -> str:
        subject = db.get(Subject, km.subject_id)
        name = subject.name if subject else "Дисциплина"
        if old is None:
            return f"«{km.title}» по {name}: {_pts(km.got)}/{_pts(km.max_points)} б"
        return f"«{km.title}» по {name}: {_pts(old)} → {_pts(km.got)} б"

    def entry(km: Km, old: float | None) -> tuple[str, str]:
        if old is None:
            body = line(km, None)
            if km.grader:
                body += f", оценил(а) {short_grader(km.grader)}"
            return "Вам оценили работу", body
        return "Балл изменился", line(km, old)

    if len(changed) == 1:
        km, old = changed[0]
        title, body = entry(km, old)
        return inbox.deliver(db, uid, subs, title, body, tag=f"pulse-{km.id}", kind="grade",
                             target=inbox.km_target(km), send=send)
    for km, old in changed:
        title, body = entry(km, old)
        inbox.add(db, uid, title, body, kind="grade", target=inbox.km_target(km))
    if not subs:
        return 0
    lines = [f"· {line(km, old)}" for km, old in changed[:3]]
    extra = len(changed) - len(lines)
    body = "\n".join(lines) + (f"\nи ещё {extra}" if extra > 0 else "")
    return send(db, subs, "Изменения в Пульсе", body, tag=f"pulse-{len(changed)}",
                url=inbox.target_url({"to": "inbox"}))


async def sync_account(db: Session, account: PulseAccount, *, send=push.send) -> dict:
    """Ручная синхронизация из приложения."""
    if not _lock.acquire(blocking=False):
        raise pulse.PulseError("Синхронизация уже идёт, подожди немного")
    try:
        try:
            data = await pulse.fetch(db, account)
        except pulse.PulseError as e:
            account.message = str(e)[:500]
            if pulse.is_auth_error(str(e)):
                account.status = "error"  # поможет только новый вход
            db.commit()
            raise
        except Exception as e:
            log.exception("Пульс: сбой ручной синхронизации")
            raise pulse.PulseError("Не удалось связаться с Пульсом, попробуй позже") from e
        return apply(db, account, data, send=send)
    finally:
        _lock.release()


def tick(now=None) -> int:
    """Фоновая синхронизация: каждому аккаунту не чаще, чем он разрешил."""
    if not _lock.acquire(blocking=False):
        return 0
    try:
        now = now or utcnow()
        with SessionLocal() as db:
            accounts = db.scalars(
                select(PulseAccount).where(PulseAccount.auto, PulseAccount.status == "ok",
                                            PulseAccount.session != "")
            ).all()
            due = [a.user_id for a in accounts
                   if not a.last_sync or now - a.last_sync >= timedelta(minutes=a.every_min)]
        sent = 0
        for uid in due:
            with SessionLocal() as db:
                account = db.get(PulseAccount, uid)
                if not account:
                    continue
                try:
                    res = apply(db, account, asyncio.run(pulse.fetch(db, account)))
                    sent += res["sent"]
                except pulse.PulseError as e:
                    log.info("Пульс (%s): %s", account.login, e)
                    account.message = str(e)[:500]
                    if pulse.is_auth_error(str(e)):
                        account.status = "error"  # сессия умерла, автосинхронизация встанет
                    else:
                        # временный сбой: повторим через 5 минут, а не через час
                        account.last_sync = now - timedelta(minutes=max(account.every_min - 5, 0))
                    db.commit()
                except Exception:
                    log.exception("Пульс (%s): сбой синхронизации", account.login)
                    account.last_sync = now - timedelta(minutes=max(account.every_min - 5, 0))
                    db.commit()
        return sent
    finally:
        _lock.release()
