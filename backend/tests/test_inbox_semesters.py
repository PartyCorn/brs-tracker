import asyncio
import os
import tempfile

os.environ["SCHEDULER"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "i.db")

from datetime import date, datetime, timezone  # noqa: E402
from urllib.parse import parse_qs, urlparse  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app import inbox, pulse, pulse_sync, scheduler  # noqa: E402
from app.main import app  # noqa: E402
from app.semesters import semester_name  # noqa: E402
from tests.test_pulse import _data  # noqa: E402


def test_target_url_and_names():
    q = parse_qs(urlparse(inbox.target_url({"to": "km", "subject": 3, "km": 12}, 7)).query)
    assert q == {"to": ["km"], "subject": ["3"], "km": ["12"], "n": ["7"]}
    assert inbox.target_url(None) == "/"
    assert semester_name(date(2026, 12, 16)) == "Осенний семестр 2026/27"
    assert semester_name(date(2027, 1, 20)) == "Осенний семестр 2026/27"
    assert semester_name(date(2027, 2, 10)) == "Осенний семестр 2026/27"
    assert semester_name(date(2027, 2, 20)) == "Весенний семестр 2026/27"
    assert semester_name(date(2027, 5, 20)) == "Весенний семестр 2026/27"


def test_scheduler_fills_inbox_and_skips_archive():
    sent = []
    fake = lambda db, subs, title, body, tag="x", url="/", **_: sent.append((title, url)) or len(subs)
    with TestClient(app) as c:
        c.post("/api/auth/register", json={"login": "inbox1", "password": "1234"})
        c.put("/api/notify/prefs", json={"enabled": True, "tz": "UTC", "evening": False})  # устройств нет: push не уйдёт
        s = c.post("/api/subjects", json={"name": "Физика"}).json()
        km = c.post("/api/kms", json={"subject_id": s["id"], "title": "КМ 1", "deadline": "2026-11-20"}).json()
        now = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)
        assert scheduler.tick(now, fake) == 0 and not sent  # без устройств push нет
        box = c.get("/api/inbox").json()
        assert box["unread"] == 1 and box["items"][0]["title"] == "Сегодня сдать: 1"
        assert box["items"][0]["target"] == {"to": "tab", "tab": "events"}

        # просроченное: «Ну что, сдал?» ведёт на КМ
        scheduler.tick(datetime(2026, 11, 21, 9, 0, tzinfo=timezone.utc), fake)
        ask = next(i for i in c.get("/api/inbox").json()["items"] if i["kind"] == "ask")
        assert ask["target"] == {"to": "km", "subject": s["id"], "km": km["id"]}

        # прочитано и очистка
        before = c.get("/api/inbox").json()["unread"]
        assert c.post("/api/inbox/read", json={"ids": [ask["id"]]}).status_code == 200
        assert c.get("/api/inbox").json()["unread"] == before - 1
        c.post("/api/inbox/read", json={"all": True})
        assert c.get("/api/inbox").json()["unread"] == 0
        assert c.delete(f"/api/inbox/{ask['id']}").status_code == 200
        assert c.delete(f"/api/inbox/{ask['id']}").status_code == 404
        c.delete("/api/inbox")
        assert c.get("/api/inbox").json()["items"] == []

        # архив молчит: напоминаний по прошлому семестру нет
        c.post("/api/reset")
        n = len(c.get("/api/inbox").json()["items"])
        scheduler.tick(datetime(2026, 11, 22, 9, 0, tzinfo=timezone.utc), fake)
        assert len(c.get("/api/inbox").json()["items"]) == n


def test_other_user_cannot_touch_inbox():
    with TestClient(app) as a:
        a.post("/api/auth/register", json={"login": "inboxa", "password": "1234"})
        from app.db import SessionLocal
        from app.models import User
        with SessionLocal() as db:
            uid = db.query(User).filter_by(login="inboxa").one().id
            row = inbox.add(db, uid, "Секрет", kind="x")
        with TestClient(app) as b:
            b.post("/api/auth/register", json={"login": "inboxb", "password": "1234"})
            assert b.delete(f"/api/inbox/{row.id}").status_code == 404
            assert b.get("/api/inbox").json()["items"] == []


def test_semester_archive_flow():
    with TestClient(app) as c:
        c.post("/api/auth/register", json={"login": "sem1", "password": "1234"})
        assert c.get("/api/semesters").json() == []
        assert c.post("/api/reset").json()["semester"] is None  # пусто: архив не создаётся
        s = c.post("/api/subjects", json={"name": "Физика"}).json()
        km = c.post("/api/kms", json={"subject_id": s["id"], "title": "КМ 1", "max_points": 10}).json()
        t = c.post("/api/tasks", json={"subject_id": s["id"], "km_id": km["id"], "title": "Сделать"}).json()
        free = c.post("/api/tasks", json={"title": "Без дисциплины"}).json()

        sem = c.post("/api/reset").json()["semester"]
        d = c.get("/api/data").json()
        assert d["subjects"] == d["kms"] == d["tasks"] == []
        listed = c.get("/api/semesters").json()
        assert [(x["id"], x["subjects"], x["kms"]) for x in listed] == [(sem, 1, 1)]

        old = c.get(f"/api/data?sem={sem}").json()
        assert len(old["subjects"]) == 1 and len(old["kms"]) == 1 and len(old["tasks"]) == 2
        assert c.get("/api/data?sem=99999").status_code == 404

        # прошлый семестр можно править и дополнять
        assert c.put(f"/api/kms/{km['id']}", json={**km, "got": 8, "status": "done"}).json()["got"] == 8
        assert c.put(f"/api/tasks/{free['id']}", json={**free, "done": True}).json()["done"] is True
        new_km = c.post("/api/kms", json={"subject_id": s["id"], "title": "КМ 2"}).json()
        new_task = c.post(f"/api/tasks?sem={sem}", json={"title": "Ещё в архив"}).json()
        s2 = c.post(f"/api/subjects?sem={sem}", json={"name": "Химия"}).json()
        old = c.get(f"/api/data?sem={sem}").json()
        assert {k["id"] for k in old["kms"]} == {km["id"], new_km["id"]}
        assert new_task["id"] in {x["id"] for x in old["tasks"]} and s2["id"] in {x["id"] for x in old["subjects"]}
        assert c.get("/api/data").json()["subjects"] == []  # текущий не засорился

        # между семестрами ничего не перетекает
        cur = c.post("/api/subjects", json={"name": "Новая"}).json()
        assert c.put(f"/api/kms/{km['id']}", json={**km, "subject_id": cur["id"]}).status_code == 400
        assert c.post("/api/tasks", json={"title": "x", "subject_id": s["id"], "km_id": None}).json()["id"]
        assert c.get("/api/data").json()["subjects"][0]["id"] == cur["id"]
        assert len(c.get("/api/data").json()["tasks"]) == 0

        # название: два семестра подряд не совпадают
        c.post("/api/reset")
        names = [x["name"] for x in c.get("/api/semesters").json()]
        assert len(names) == 2 and len(set(names)) == 2
        assert c.put(f"/api/semesters/{sem}", json={"name": "Осень 2026"}).json()["name"] == "Осень 2026"

        # удаление семестра убирает и его данные
        assert c.delete(f"/api/semesters/{sem}").status_code == 200
        assert c.get(f"/api/data?sem={sem}").status_code == 404
        assert [x["id"] for x in c.get("/api/semesters").json()] != [sem]


def test_pulse_ignores_archive(monkeypatch):
    async def fake_fetch(db, account):
        return _data()

    monkeypatch.setattr(pulse, "fetch", fake_fetch)
    with TestClient(app) as c:
        c.post("/api/auth/register", json={"login": "sem2", "password": "1234"})
        s = c.post("/api/subjects", json={"name": "Физика"}).json()
        c.post("/api/kms", json={"subject_id": s["id"], "title": "Лабораторная 1", "max_points": 5})
        from app.db import SessionLocal
        from app.models import PulseAccount, User
        with SessionLocal() as db:
            uid = db.query(User).filter_by(login="sem2").one().id
            db.add(PulseAccount(user_id=uid, status="ok", session=pulse.encrypt(db, {"Pulse.Auth.Cookie": "x"})))
            db.commit()
        sync = lambda: asyncio.run(pulse_sync.sync_account(*_acc(uid), send=lambda *a, **k: 1))
        def _acc(u):
            db = SessionLocal()
            return db, db.query(PulseAccount).filter_by(user_id=u).one()
        sync()
        did = c.get("/api/pulse").json()["disciplines"][0]["id"]
        c.post("/api/pulse/resolve", json={"choices": [{"id": did, "link": str(s["id"])}]})
        sync()
        sem = c.post("/api/reset").json()["semester"]
        sync()  # новая дисциплина Пульса ждёт выбора и не трогает архив
        assert c.get("/api/pulse").json()["disciplines"][0]["link"] == ""
        old = c.get(f"/api/data?sem={sem}").json()
        assert len(old["subjects"]) == 1 and len(old["kms"]) == 1
        assert c.get("/api/data").json()["subjects"] == []


def test_restore_semester():
    with TestClient(app) as c:
        c.post("/api/auth/register", json={"login": "sem3", "password": "1234"})
        a = c.post("/api/subjects", json={"name": "Старая"}).json()
        c.post("/api/kms", json={"subject_id": a["id"], "title": "КМ"})
        old = c.post("/api/reset").json()["semester"]
        b = c.post("/api/subjects", json={"name": "Новая"}).json()
        r = c.post(f"/api/semesters/{old}/restore").json()
        assert r["archived"]
        d = c.get("/api/data").json()
        assert [x["name"] for x in d["subjects"]] == ["Старая"] and len(d["kms"]) == 1
        arch = c.get("/api/semesters").json()
        assert [x["id"] for x in arch] == [r["archived"]] and arch[0]["subjects"] == 1
        assert c.get(f"/api/data?sem={old}").status_code == 404  # прежняя запись семестра исчезла
        assert c.get(f"/api/data?sem={r['archived']}").json()["subjects"][0]["id"] == b["id"]
        assert c.post("/api/semesters/99999/restore").status_code == 404
