import asyncio
import os
import tempfile

os.environ["SCHEDULER"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "p.db")

from fastapi.testclient import TestClient  # noqa: E402

from app import pulse, pulse_sync  # noqa: E402
from app.main import app  # noqa: E402
from app.pulse import PulseData, PulseKm, PulseSubject  # noqa: E402


def _data(name="Физика", got=8.0, kind="ЗАЧ"):
    return PulseData(
        subjects=[PulseSubject(
            discipline_id="11111111-2222-3333-4444-555555555555",
            name=name, att=18, ach=5, exam=30, bonus=2, ctl=12, kind=kind,
            url="https://moodle.mirea.ru/course/view.php?id=77",
            kms=[PulseKm(
                module_id="mod-1", title="Лабораторная 1", max_points=10, got=got,
                grader="Иванов И.И.", feedback="Отлично",
                url="https://moodle.mirea.ru/mod/assign/view.php?id=mod-1",
            )],
        )],
        student_id="99999999-8888-7777-6666-555555555555",
        cookies={"Pulse.Auth.Cookie": "x"},
    )


def test_pulse_api():
    with TestClient(app) as c:
        c.post("/api/auth/register", json={"login": "pulse1", "password": "1234"})
        st = c.get("/api/pulse").json()
        assert st["status"] == "off" and st["subjects"] == 0 and st["need_code"] is False
        assert c.post("/api/pulse/login", json={"login": "user", "password": ""}).status_code == 400
        assert c.post("/api/pulse/sync").status_code == 400  # входа ещё нет
        pr = c.put("/api/pulse/prefs", json={"auto": False, "scores": True, "push_changes": True, "every_min": 30}).json()
        assert pr["auto"] is False and pr["every_min"] == 30
        assert c.post("/api/pulse/unlink").json()["status"] == "off"


def test_pulse_sync(monkeypatch):
    sent = []

    async def fake_fetch(db, account):
        return _data()

    monkeypatch.setattr(pulse, "fetch", fake_fetch)
    with TestClient(app) as c:
        c.post("/api/auth/register", json={"login": "pulse2", "password": "1234"})
        s = c.post("/api/subjects", json={"name": "Физика"}).json()
        km = c.post("/api/kms", json={"subject_id": s["id"], "title": "Лабораторная 1", "max_points": 5}).json()

        # делаем вид, что вход уже выполнен
        from app.db import SessionLocal
        from app.models import PulseAccount, PushSub, User
        with SessionLocal() as db:
            uid = db.query(User).filter_by(login="pulse2").one().id
            acc = PulseAccount(user_id=uid, status="ok",
                               session=pulse.encrypt(db, {"Pulse.Auth.Cookie": "x"}))
            db.add(acc)
            db.add(PushSub(user_id=uid, endpoint="https://push.example/1", p256dh="a", auth="b"))
            db.commit()

        with SessionLocal() as db:
            acc = db.query(PulseAccount).filter_by(user_id=uid).one()
            res = asyncio.run(pulse_sync.sync_account(db, acc, send=lambda *a, **k: sent.append(a) or 1))

        assert res["pending"] == 1 and res["kms"] == 0  # без выбора ничего не переносим
        seen = c.get("/api/pulse").json()["disciplines"][0]
        assert seen["link"] == "" and seen["suggest"] == str(s["id"])
        c.post("/api/pulse/resolve", json={"choices": [{"id": seen["id"], "link": str(s["id"])}]})
        with SessionLocal() as db:
            acc = db.query(PulseAccount).filter_by(user_id=uid).one()
            res = asyncio.run(pulse_sync.sync_account(db, acc, send=lambda *a, **k: sent.append(a) or 1))
        assert res["pending"] == 0 and res["updated_kms"] == 1
        d = c.get("/api/data").json()
        sub = next(x for x in d["subjects"] if x["name"] == "Физика")
        assert sub["pulse_id"].startswith("1111") and sub["pulse_ctl"] == 12
        assert sub["kind"] == "ЗАЧ" and sub["pulse_url"].startswith("https://moodle")
        assert sub["att"] == 18 and sub["exam"] == 30 and sub["exam_bonus"] == 2
        row = next(x for x in d["kms"] if x["id"] == km["id"])
        assert row["got"] == 8 and row["max_points"] == 10
        assert row["grader"] == "Иванов И.И." and row["feedback"] == "Отлично"
        assert row["pulse_url"].endswith("id=mod-1")
        assert not sent  # первая синхронизация — это перенос, а не изменение

        # появилась новая оценка — пора слать push
        async def fake2(db, account):
            return _data(got=9.5)
        monkeypatch.setattr(pulse, "fetch", fake2)
        with SessionLocal() as db:
            acc = db.query(PulseAccount).filter_by(user_id=uid).one()
            res = asyncio.run(pulse_sync.sync_account(db, acc, send=lambda *a, **k: sent.append(a) or 1))
        assert res["changes"] == 1 and res["sent"] == 1 and sent
        title, body = sent[-1][2], sent[-1][3]
        assert title == "Балл изменился" and "8 → 9.5" in body and "Физика" in body

        st = c.get("/api/pulse").json()
        assert st["status"] == "ok" and st["subjects"] == 1 and st["kms"] >= 1 and st["last_sync"]
        assert st["disciplines"] and st["disciplines"][0]["name"] == "Физика"

        # запретили синхронизировать дисциплину — при следующей синхронизации она отвязается
        did = st["disciplines"][0]["id"]
        st = c.post("/api/pulse/resolve", json={"choices": [{"id": did, "link": "skip"}]}).json()
        assert st["disciplines"][0]["link"] == "skip"
        with SessionLocal() as db:
            acc = db.query(PulseAccount).filter_by(user_id=uid).one()
            res = asyncio.run(pulse_sync.sync_account(db, acc, send=lambda *a, **k: sent.append(a) or 1))
        assert res["subjects"] == 1  # Пульс всё равно отчитался, но мы его пропустили
        d = c.get("/api/data").json()
        sub = next(x for x in d["subjects"] if x["name"] == "Физика")
        assert sub["pulse_id"] == ""
        assert c.get("/api/pulse").json()["subjects"] == 0
