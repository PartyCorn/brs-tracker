"""Раз в минуту проверяет, не пора ли слать сводку или личное напоминание."""
import asyncio
import logging
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select

from . import inbox, pulse_sync, push, subject_events
from .db import SessionLocal
from .models import Km, NotifLog, NotifPrefs, PushSub, Subject, SubjectEvent, Task
from .reminders import build_ask, build_digest, build_evening, build_event_alert, collect, need_points

log = logging.getLogger("brs.scheduler")
DIGEST_WINDOW = timedelta(hours=3)  # если сервер проспал время сводки, ещё можно догнать
REMIND_WINDOW = timedelta(hours=12)
ASK_ACTIONS = [{"action": "done", "title": "Сдал"}, {"action": "snooze", "title": "Напомнить завтра"}]


def tick(now_utc: datetime | None = None, send=push.send) -> int:
    """Одна проверка. Возвращает число отправленных уведомлений."""
    now_utc = now_utc or datetime.now(timezone.utc)
    sent = 0
    with SessionLocal() as db:
        db.execute(delete(NotifLog).where(NotifLog.sent_at < now_utc.replace(tzinfo=None) - timedelta(days=30)))
        subject_events.prune(db, now_utc.date())  # старые зачёты и экзамены не доживают до нового семестра
        for prefs in db.scalars(select(NotifPrefs).where(NotifPrefs.enabled)).all():
            subs = db.scalars(select(PushSub).where(PushSub.user_id == prefs.user_id)).all()
            if prefs.mute_until and prefs.mute_until > now_utc.astimezone(timezone.utc).replace(tzinfo=None):
                subs = []  # пауза глушит push, а лента в приложении продолжает заполняться
            try:
                tz = ZoneInfo(prefs.tz)
            except Exception:
                tz = ZoneInfo("UTC")
            now = now_utc.astimezone(tz)
            seen = lambda key: db.scalar(select(NotifLog.id).where(NotifLog.user_id == prefs.user_id, NotifLog.key == key)) is not None
            mark = lambda key: (db.add(NotifLog(user_id=prefs.user_id, key=key)), db.commit())
            rows = lambda m: db.scalars(select(m).where(m.user_id == prefs.user_id, m.semester_id.is_(None))).all()  # архив не трогаем
            kms_by_id = {k.id: k for k in rows(Km)}
            tasks_by_id = {t.id: t for t in rows(Task)}
            where = lambda kind, ref: inbox.km_target(kms_by_id[ref]) if kind == "km" else inbox.task_target(tasks_by_id[ref])
            put = lambda title, body, **kw: inbox.deliver(db, prefs.user_id, subs, title, body, send=send, **kw)

            hh, mm = map(int, prefs.digest_time.split(":"))
            start = datetime.combine(now.date(), time(hh, mm), tz)
            key = f"digest:{now.date()}"
            if start <= now < start + DIGEST_WINDOW and (prefs.weekends or now.weekday() < 5) and not seen(key):
                mark(key)
                items = collect(rows(Subject), rows(Km), rows(Task), prefs.skip_secured)
                msg = build_digest(items, now.date(), prefs.big_lead)
                if msg:
                    sent += put(msg[0], msg[1], tag="digest", kind="digest", target=inbox.tab_target("events"))
                week = sum(1 for i in items if 0 < (i.due - now.date()).days <= 7)
                wkey = "overload:{}-{}".format(*now.isocalendar()[:2])
                if prefs.overload and week >= 4 and not seen(wkey):
                    mark(wkey)
                    sent += put("Впереди завал", f"Сроков за неделю: {week}. Начни что-то заранее.", tag="overload", kind="overload", target=inbox.tab_target("events"))
                for it in items:  # «Ну что, сдал?»: на следующий день после срока и ещё раз, если просили напомнить
                    n = (now.date() - it.due).days
                    base = f"ask:{it.kind}:{it.ref}"
                    if it.kind and 1 <= n <= 3 and (n == 1 and not seen(base) or seen(f"{base}:again:{now.date()}")):
                        mark(base)
                        title, body = build_ask(it, n)
                        sent += put(title, body, tag=base, kind="ask", target=where(it.kind, it.ref), act={"kind": it.kind, "id": it.ref, "src": "ask"}, actions=ASK_ACTIONS)
                for k in kms_by_id.values():
                    if not prefs.wait_days or k.status != "wait" or not k.wait_since:
                        continue
                    n = (now.date() - k.wait_since).days
                    skey = f"stale:{k.id}:{n // prefs.wait_days}"
                    if n >= prefs.wait_days and not seen(skey):
                        mark(skey)
                        sent += put("Оценка зависла", f"{k.title}: ждёт уже {n} дн. Стоит уточнить.", tag=f"stale-{k.id}", kind="stale", target=inbox.km_target(k))

            if prefs.ev_on and start <= now < start + DIGEST_WINDOW:
                # консультации, зачёты и экзамены: за сколько дней, как настроил человек (утром, вместе со сводкой)
                leads = {int(x) for x in prefs.ev_lead.split(",") if x.strip().isdigit()}
                on = {"consult": prefs.ev_consult, "credit": prefs.ev_credit, "course": prefs.ev_credit, "exam": prefs.ev_exam}  # курсовая вместе с зачётами
                subj = {s.id: s for s in rows(Subject)}
                all_kms = rows(Km)
                for ev in db.scalars(select(SubjectEvent).where(SubjectEvent.user_id == prefs.user_id)).all():
                    s = subj.get(ev.subject_id)
                    n = (ev.day - now.date()).days
                    ekey = f"ev:{ev.id}:{ev.day}:{n}"
                    if not s or s.muted or not on.get(ev.kind) or n not in leads or seen(ekey):
                        continue
                    mark(ekey)
                    title, body = build_event_alert(ev.kind, s.name, ev.day, ev.time, ev.room, now.date(), need_points(s, all_kms, ev.kind))
                    sent += put(title, body, tag=f"event-{ev.id}", kind="event", target=inbox.tab_target("events"))

            if prefs.evening:
                eh, em = map(int, prefs.evening_time.split(":"))
                estart = datetime.combine(now.date(), time(eh, em), tz)
                ekey = f"evening:{now.date()}"
                if estart <= now < estart + DIGEST_WINDOW and not seen(ekey):
                    mark(ekey)
                    items = collect(rows(Subject), rows(Km), rows(Task), prefs.skip_secured)
                    msg = build_evening(items, now.date())
                    if msg:
                        sent += put(msg[0], msg[1], tag="evening", kind="evening", target=inbox.tab_target("events"))

            for t in rows(Task):
                if t.done or not t.remind_at:
                    continue
                at = datetime.fromisoformat(t.remind_at).replace(tzinfo=tz)
                key = f"remind:{t.id}:{t.remind_at}"
                if at <= now < at + REMIND_WINDOW and not seen(key):
                    mark(key)
                    sent += put("Напоминание", t.title, tag=f"task-{t.id}", kind="remind", target=inbox.task_target(t), act={"kind": "task", "id": t.id, "src": "remind"}, actions=[{"action": "done", "title": "Готово"}, {"action": "snooze", "title": "Завтра"}])
    return sent


async def run() -> None:
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            log.exception("ошибка планировщика")
        try:
            # баллы из Пульса: своим ходом, чтобы не зависеть от уведомлений
            await asyncio.to_thread(pulse_sync.tick)
        except Exception:
            log.exception("ошибка синхронизации с Пульсом")
        await asyncio.sleep(60)
