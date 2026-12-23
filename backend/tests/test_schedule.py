import asyncio
import os
import tempfile
from datetime import date, datetime, timedelta, timezone

os.environ["SCHEDULER"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "s.db")

from fastapi.testclient import TestClient  # noqa: E402

from app import pulse, pulse_sync, reminders, scheduler, schedule  # noqa: E402
from app.main import app  # noqa: E402
from app.pulse import PulseData, PulseKm, PulseSubject  # noqa: E402
from app.schedule import Lesson  # noqa: E402

TODAY = date(2026, 12, 21)


def L(day, name="Физика", kind="ПР", time="10:40"):
    return Lesson(day, time, name, kind)


def test_kinds():
    assert schedule.kind_of(L(TODAY, kind="ЗАЧ")) == "credit"
    assert schedule.kind_of(L(TODAY, kind="Экзамен")) == "exam"
    assert schedule.kind_of(L(TODAY, name="Консультация перед экзаменом", kind="")) == "consult"
    assert schedule.kind_of(L(TODAY, kind="Консультация")) == "consult"
    assert schedule.kind_of(L(TODAY)) == ""
    # курсовая это не зачёт, даже если защита идёт как «зачёт с оценкой»; обычные пары по ней не события
    assert schedule.kind_of(L(TODAY, "Курсовая работа (Фронтенд-разработка)", "ЗАЧ")) == "course"
    assert schedule.kind_of(L(TODAY, "Защита курсового проекта", "")) == "course"
    assert schedule.kind_of(L(TODAY, "Курсовая работа", "ПР")) == ""
    assert schedule.kind_of(L(TODAY, "Консультация по курсовой работе", "")) == "consult"


def test_pick_event_and_horizon():
    names = ["Физика"]
    lessons = [L(date(2027, 1, 12), kind="Консультация"), L(date(2027, 1, 14), kind="Экзамен"),
               L(date(2027, 2, 10), kind="Экзамен"), L(date(2026, 12, 1), kind="Экзамен"), L(date(2027, 1, 14), "Химия", "Экзамен")]
    assert schedule.pick_event(lessons, names, "exam", TODAY).day == date(2027, 1, 14)  # ближайший будущий, а не пересдача
    assert schedule.pick_event(lessons, names, "consult", TODAY).day == date(2027, 1, 12)
    assert schedule.pick_event(lessons, names, "credit", TODAY) is None
    assert schedule.pick_event(lessons[3:4], names, "exam", TODAY) is None  # давно прошедшее в новом семестре не нужно
    assert schedule.pick_event([L(TODAY - timedelta(days=2), kind="Экзамен")], names, "exam", TODAY) is not None  # только что прошедшее ещё видно
    assert schedule.horizon_end(date(2026, 12, 22)) == date(2027, 2, 28)  # сессия до февраля
    assert schedule.horizon_end(date(2027, 3, 5)) == date(2027, 7, 15)
    assert schedule.belongs(L(TODAY, "Физика. Консультация"), names)
    front = ["Фронтенд-разработка"]
    assert schedule.belongs(L(TODAY, "Курсовая работа (Фронтенд-разработка)", "ЗАЧ"), front)
    assert schedule.belongs(L(TODAY, "Защита курсовой работы по дисциплине Фронтенд-разработка"), front)
    assert schedule.belongs(L(TODAY, "Фронтенд-разработка (курсовая работа)", "ЗАЧ"), front)
    assert not schedule.belongs(L(TODAY, "Курсовая работа (Базы данных)", "ЗАЧ"), front)
    mix = [L(date(2027, 1, 20), "Курсовая работа (Фронтенд-разработка)", "ЗАЧ"), L(date(2027, 1, 22), "Фронтенд-разработка", "Экзамен")]
    assert schedule.pick_event(mix, front, "course", TODAY).day == date(2027, 1, 20)
    assert schedule.pick_event(mix, front, "credit", TODAY) is None  # курсовая не превращается в зачёт


def test_class_day_before():
    days = {date(2026, 12, 22), date(2026, 12, 24)}
    until = TODAY + timedelta(days=34)
    assert schedule.class_day_before(days, date(2026, 12, 23), TODAY, until) == date(2026, 12, 22)
    assert schedule.class_day_before(days, date(2026, 12, 31), TODAY, until) == date(2026, 12, 24)
    assert schedule.class_day_before(days, date(2026, 12, 21), TODAY, until) is None
    got = schedule.class_day_before({date(2026, 12, 22)}, date(2027, 2, 10), TODAY, until)
    assert got is not None and got > until and (got - date(2026, 12, 22)).days % 14 == 0


def test_need_points_and_alert():
    from types import SimpleNamespace as NS
    s = NS(id=1, att=18, ach=2, exam_bonus=0, exam=None, goal="4")
    km = NS(subject_id=1, status="done", got=25, min_points=5)
    assert reminders.need_points(s, [km], "exam") == "Для цели нужно 15 из 40 на экзамене"  # 60 - (18 + 2 + 25)
    assert reminders.need_points(s, [], "consult") == ""
    assert "недостижима" in reminders.need_points(NS(id=1, att=0, ach=0, exam_bonus=0, exam=None, goal="5"), [], "exam")
    assert "хватает" in reminders.need_points(NS(id=1, att=20, ach=10, exam_bonus=0, exam=None, goal="3"), [km], "credit")
    assert reminders.need_points(NS(id=1, att=0, ach=0, exam_bonus=0, exam=30, goal="4"), [], "exam") == ""  # уже сдан
    title, body = reminders.build_event_alert("exam", "Физика", date(2027, 1, 14), "10:00", "А-101", date(2027, 1, 11), "Для цели нужно 15 из 40 на экзамене")
    assert title == "Экзамен через 3 дня" and body == "Физика: 14.01, 10:00, А-101. Для цели нужно 15 из 40 на экзамене"
    assert reminders.build_event_alert("consult", "Физика", TODAY, "", "", TODAY, "")[0] == "Консультация сегодня"


def test_events_sync_deadline_alerts(monkeypatch):
    now_day = datetime.now(schedule.MZ).date()
    class_day = now_day + timedelta(days=3)
    due = now_day + timedelta(days=6)
    cons, exam = now_day + timedelta(days=20), now_day + timedelta(days=25)  # за ближними неделями; не дальше 30 дней, иначе чистка журнала съест отметки

    state = {"exam": exam}

    def data():
        lessons = [L(class_day), L(cons, kind="Консультация"), L(state["exam"], kind="Экзамен", time="09:00")]
        return PulseData(
            subjects=[PulseSubject(
                discipline_id="11111111-2222-3333-4444-555555555555", name="Физика", att=18, kind="ЭКЗ",
                kms=[PulseKm(module_id="m1", title="Лабораторная 1", max_points=10, due=due)])],
            student_id="s", cookies={"Pulse.Auth.Cookie": "x"}, lessons=lessons)

    async def fake(db, account):
        return data()

    monkeypatch.setattr(pulse, "fetch", fake)
    sent = []
    send = lambda db, subs, title, body, tag="x", url="/", **_: sent.append((title, body)) or len(subs)
    with TestClient(app) as c:
        c.post("/api/auth/register", json={"login": "sch1", "password": "1234"})
        s = c.post("/api/subjects", json={"name": "Физика", "goal": "3"}).json()
        from app.db import SessionLocal
        from app.models import PulseAccount, PushSub, User
        monkeypatch.setattr(scheduler, "SessionLocal", SessionLocal)  # другой тест перезагружает app.db
        with SessionLocal() as db:
            uid = db.query(User).filter_by(login="sch1").one().id
            db.add(PulseAccount(user_id=uid, status="ok", session=pulse.encrypt(db, {"Pulse.Auth.Cookie": "x"}),
                                links='{"11111111-2222-3333-4444-555555555555": "%d"}' % s["id"]))
            db.add(PushSub(user_id=uid, endpoint="https://push.example/9", p256dh="a", auth="b"))
            db.commit()

        def sync():
            with SessionLocal() as db:
                acc = db.query(PulseAccount).filter_by(user_id=uid).one()
                return asyncio.run(pulse_sync.sync_account(db, acc, send=send))

        sync()
        d = c.get("/api/data").json()
        km = d["kms"][0]
        assert km["deadline"] == class_day.isoformat() and km["deadline_auto"] is True
        ev = {e["kind"]: e for e in d["events"]}
        assert set(ev) == {"consult", "exam"} and ev["exam"]["day"] == exam.isoformat() and ev["exam"]["time"] == "09:00" and ev["exam"]["auto"]
        assert not sent  # первая синхронизация молчит

        # свой срок и правка даты руками расписание не трогает
        mine = (now_day + timedelta(days=5)).isoformat()
        km["deadline"] = mine
        assert c.put(f"/api/kms/{km['id']}", json={k: v for k, v in km.items() if k != "id"}).json()["deadline_auto"] is False
        cons_ev = ev["consult"]
        manual = (cons + timedelta(days=1)).isoformat()
        r = c.put(f"/api/events/{cons_ev['id']}", json={"subject_id": s["id"], "kind": "consult", "day": manual, "time": "", "room": "А-1"}).json()
        assert r["auto"] is False
        # перенос экзамена: уведомление и новая дата
        state["exam"] = exam + timedelta(days=2)
        sync()
        d = c.get("/api/data").json()
        assert d["kms"][0]["deadline"] == mine
        ev = {e["kind"]: e for e in d["events"]}
        assert ev["exam"]["day"] == state["exam"].isoformat() and ev["consult"]["day"] == manual
        assert sent and sent[-1][0] == "Экзамен перенесён" and "Физика" in sent[-1][1]

        # задача к событию идёт за его датой; своих событий можно задать сколько угодно
        t = c.post("/api/tasks", json={"title": "Решить билеты", "subject_id": s["id"], "event_id": ev["exam"]["id"], "deadline": ev["exam"]["day"], "start": ev["exam"]["day"]}).json()
        assert t["event_id"] == ev["exam"]["id"]
        s2 = c.post("/api/subjects", json={"name": "Химия"}).json()
        assert c.post("/api/tasks", json={"title": "x", "subject_id": s2["id"], "event_id": ev["exam"]["id"]}).status_code == 400
        a1 = c.post("/api/events", json={"subject_id": s2["id"], "kind": "consult", "day": "2027-01-20", "time": "11:30"}).json()
        a2 = c.post("/api/events", json={"subject_id": s2["id"], "kind": "consult", "day": "2027-01-21"}).json()
        assert a1["auto"] is False and a1["id"] != a2["id"]
        moved_to = (state["exam"] + timedelta(days=1)).isoformat()
        e = ev["exam"]
        c.put(f"/api/events/{e['id']}", json={"subject_id": s["id"], "kind": "exam", "day": moved_to, "time": "09:00"})
        task = next(x for x in c.get("/api/data").json()["tasks"] if x["id"] == t["id"])
        assert task["deadline"] == moved_to and task["start"] == moved_to  # задача поехала за экзаменом
        c.put(f"/api/events/{e['id']}", json={"subject_id": s["id"], "kind": "exam", "day": state["exam"].isoformat(), "time": "09:00"})
        # уведомления: по умолчанию за 7, 3, 1 день и в день события, утром
        r = c.put("/api/notify/prefs", json={"enabled": True, "digest_time": "09:00", "tz": "Europe/Moscow", "evening": False})
        assert r.status_code == 200, r.text
        day = state["exam"] - timedelta(days=3)
        at = lambda dd, h: datetime(dd.year, dd.month, dd.day, h - 3, 0, tzinfo=timezone.utc)
        n0 = len(sent)
        scheduler.tick(at(day, 9), send)
        titles = [x[0] for x in sent[n0:]]
        assert "Экзамен через 3 дня" in titles
        assert "Для цели нужно 22 из 40 на экзамене" in next(b for t_, b in sent[n0:] if t_ == "Экзамен через 3 дня")
        n1 = len(sent)
        scheduler.tick(at(day, 9) + timedelta(minutes=5), send)
        assert len(sent) == n1  # повторно не шлём
        # отключили экзамены: молчим
        c.put("/api/notify/prefs", json={"enabled": True, "digest_time": "09:00", "tz": "Europe/Moscow", "evening": False, "ev_exam": False})
        scheduler.tick(at(day + timedelta(days=2), 9), send)
        assert not any(x[0] == "Экзамен завтра" for x in sent)
        assert c.put("/api/notify/prefs", json={"ev_lead": "a,b"}).status_code == 422

        c.delete(f"/api/events/{ev['exam']['id']}")
        assert all(e["kind"] != "exam" for e in c.get("/api/data").json()["events"])
        assert next(x for x in c.get("/api/data").json()["tasks"] if x["id"] == t["id"])["event_id"] is None
        # давние события уходят сами
        with SessionLocal() as db:
            from app.models import SubjectEvent
            from app import subject_events
            db.add(SubjectEvent(user_id=uid, subject_id=s["id"], kind="credit", day=now_day - timedelta(days=40), auto=False))
            db.commit()
            assert subject_events.prune(db, now_day) == 1
        c.post("/api/reset")
        assert c.get("/api/data").json()["events"] == []
