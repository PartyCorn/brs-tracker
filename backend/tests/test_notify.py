import os
import tempfile

os.environ["SCHEDULER"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "n.db")

from datetime import date, datetime, timezone  # noqa: E402
from types import SimpleNamespace as NS  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app import scheduler  # noqa: E402
from app.main import app  # noqa: E402
from app.prep import guess  # noqa: E402
from app.reminders import Item, build_digest, build_evening, collect, secured_ids  # noqa: E402

D = date(2026, 11, 20)


def test_digest_modes():
    items = [
        Item("Тест (Физика)", date(2026, 11, 20), "normal", None),
        Item("Лаба (Химия)", date(2026, 11, 21), "class", None),
        Item("Курсовая (НиАСПО)", date(2026, 11, 25), "big", 5),
        Item("Реферат (Фил.)", date(2026, 11, 22), "big", 5),
        Item("Эссе (Ист.)", date(2026, 11, 24), "normal", None),  # рано, молчим
        Item("Старое (Мат.)", date(2026, 11, 19), "normal", None),
    ]
    title, body = build_digest(items, D)
    assert title == "Сегодня сдать: 1"
    assert "Сегодня: Тест (Физика)" in body
    assert "Завтра: Лаба (Химия) (на паре)" in body
    assert "Курсовая (НиАСПО), через 5 дней" in body and "Реферат (Фил.), через 2 дня" in body
    assert "Эссе" not in body and "Просрочено: Старое (Мат.), 1 день назад" in body
    assert build_digest([Item("Далеко", date(2026, 12, 30), "normal", None)], D) is None
    assert build_digest([Item("Большое", date(2026, 11, 28), "big", 5)], D) is None  # ещё рано начинать
    assert build_digest([Item("Большое", date(2026, 11, 24), "big", 5)], D)[0] == "Большие работы в процессе"  # каждый день внутри окна
    assert build_digest([Item("Давно", date(2026, 11, 1), "normal", None)], D) is None  # старше недели молчим


def test_evening_and_guess():
    items = [Item("Тест", date(2026, 11, 21), "normal", None), Item("Курсовая", date(2026, 11, 23), "big", 5), Item("Эссе", date(2026, 11, 23), "normal", None)]
    title, body = build_evening(items, D)
    assert title == "Завтра сдать: 1" and "Большое скоро: Курсовая, через 3 дня" in body and "Эссе" not in body
    assert build_evening([Item("Далеко", date(2026, 12, 30), "normal", None)], D) is None
    assert guess("auto", "Курсовая работа", None) == "big" and guess("auto", "кр2", 12) == "big" and guess("auto", "красный тест", 5) == "normal"
    assert guess("auto", "Устная беседа", 15) == "class" and guess("auto", "Практика 3", 20) == "big" and guess("auto", "Тест", 10) == "normal"
    assert guess("normal", "Курсовая", 50) == "normal"  # явный выбор важнее


def test_collect_skips_secured_and_dedupes_km_task():
    s_ok = NS(id=1, name="Закрытая", att=20, ach=0, exam=None, exam_bonus=0, goal="z")
    s_hot = NS(id=2, name="Горящая", att=20, ach=0, exam=None, exam_bonus=0, goal="5")
    kms = [
        NS(id=1, subject_id=1, title="КМ1", got=30, min_points=10, status="done", counts=True, deadline=None, window_end=date(2026, 11, 21), prep="auto", lead=None, max_points=10),
        NS(id=2, subject_id=1, title="КМ2", got=None, min_points=0, status="open", counts=False, deadline=None, window_end=date(2026, 11, 21), prep="auto", lead=None, max_points=10),
        NS(id=3, subject_id=2, title="КМ3", got=None, min_points=0, status="open", counts=True, deadline=date(2026, 11, 21), window_end=None, prep="auto", lead=None, max_points=10),
    ]
    tasks = [NS(id=1, subject_id=2, km_id=3, title="Задача КМ3", deadline=date(2026, 11, 21), done=False, prep="class", lead=None)]
    assert secured_ids([s_ok, s_hot], kms) == {1}
    s_exam = NS(id=3, name="Экзамен", att=20, ach=0, exam=35, exam_bonus=5, goal="4")
    assert secured_ids([s_exam], []) == {3}  # семестровый контроль идёт в зачёт цели
    got = collect([s_ok, s_hot], kms, tasks)
    assert [i.label for i in got] == ["Задача КМ3 (Горящая)"]  # КМ3 заменена задачей, закрытая молчит
    assert len(collect([s_ok, s_hot], kms, [])) == 1
    assert len(collect([s_ok, s_hot], kms, [], skip_secured=False)) == 2


def test_push_api_and_scheduler():
    sent = []
    fake = lambda db, subs, title, body, tag="x", url="/", **_: sent.append((title, body, tag)) or len(subs)
    with TestClient(app) as c:
        assert c.get("/api/push/key").status_code == 401
        c.post("/api/auth/register", json={"login": "pushuser", "password": "1234"})
        key = c.get("/api/push/key").json()["key"]
        assert len(key) == 87 and key == c.get("/api/push/key").json()["key"]  # 65 байт в base64url
        assert c.get("/api/notify/prefs").json() == {"enabled": False, "digest_time": "09:00", "tz": "UTC", "weekends": True, "skip_secured": True, "big_lead": 5, "evening": True, "evening_time": "20:00", "wait_days": 14, "overload": True, "ev_on": True, "ev_consult": True, "ev_credit": True, "ev_exam": True, "ev_lead": "7,3,1,0", "devices": 0, "mute_until": None}
        assert c.post("/api/push/test").status_code == 400
        sub = {"endpoint": "https://push.example/abc", "keys": {"p256dh": "k" * 20, "auth": "a" * 10}}
        assert c.post("/api/push/subscribe", json=sub).json() == {"devices": 1}
        assert c.post("/api/push/subscribe", json=sub).json() == {"devices": 1}  # повтор не плодит устройства
        p = c.put("/api/notify/prefs", json={"enabled": True, "digest_time": "09:00", "tz": "Europe/Moscow", "weekends": True, "skip_secured": True, "big_lead": 4, "evening": False}).json()
        assert p["devices"] == 1 and p["tz"] == "Europe/Moscow"
        assert c.put("/api/notify/prefs", json={"digest_time": "25:99"}).status_code == 422

        s = c.post("/api/subjects", json={"name": "Физика", "goal": "5"}).json()
        c.post("/api/kms", json={"subject_id": s["id"], "title": "КМ 1", "deadline": "2026-11-20", "prep": "class", "lead": 3})
        t = c.post("/api/tasks", json={"title": "Позвонить", "remind_at": "2026-11-20T18:30", "prep": "big", "lead": 7}).json()
        assert t["prep"] == "big" and t["remind_at"] == "2026-11-20T18:30"
        assert c.post("/api/tasks", json={"title": "x", "remind_at": "завтра"}).status_code == 422

        at = lambda h, m: datetime(2026, 11, 20, h - 3, m, tzinfo=timezone.utc)  # Москва = UTC+3
        assert scheduler.tick(at(8, 59), fake) == 0  # рано
        assert scheduler.tick(at(9, 0), fake) == 1 and sent[-1][0] == "Сегодня сдать: 1"
        assert scheduler.tick(at(9, 5), fake) == 0  # сводка за день одна
        assert scheduler.tick(at(18, 30), fake) == 1 and sent[-1] == ("Напоминание", "Позвонить", f"task-{t['id']}")
        assert scheduler.tick(at(18, 40), fake) == 0
        assert scheduler.tick(datetime(2026, 11, 21, 12, 0, tzinfo=timezone.utc), fake) == 0  # сводка на следующий день: 21-го сдавать уже нечего, а КМ просрочена вчера
        c.put("/api/notify/prefs", json={"enabled": False, "tz": "Europe/Moscow"})
        assert scheduler.tick(at(9, 0), fake) == 0
        assert c.post("/api/push/unsubscribe", json={"endpoint": sub["endpoint"]}).json() == {"devices": 0}


def test_migration_keeps_data():
    from alembic import command
    from alembic.config import Config
    from app.config import ROOT
    path = os.path.join(tempfile.mkdtemp(), "old.db")
    os.environ["DATABASE_URL"] = "sqlite:///" + path
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    import importlib, app.db, app.config
    importlib.reload(app.config); importlib.reload(app.db)
    command.upgrade(cfg, "0001")
    e = create_engine("sqlite:///" + path)
    with e.begin() as cn:
        cn.execute(text("insert into users(id,login,salt,pw_hash) values (1,'u','s','h')"))
        cn.execute(text("insert into subjects(id,user_id,name,kind,goal,att,ach,exam_bonus) values (1,1,'П','ЭКЗ','4',20,0,0)"))
        cn.execute(text("insert into kms(id,user_id,subject_id,title,max_points,min_points,status,counts,pos) values (1,1,1,'К',10,0,'open',1,0)"))
        cn.execute(text("insert into tasks(id,user_id,subject_id,km_id,title,done,star,note) values (1,1,1,1,'Т',0,0,'')"))
    command.upgrade(cfg, "head")
    with e.begin() as cn:
        assert cn.execute(text("select km_id, prep, remind_at from tasks")).one() == (1, "auto", None)  # normal стал auto
        assert cn.execute(text("select prep, lead from kms")).one() == ("auto", None)
        assert cn.execute(text("select seen_version from users")).one() == ("",)


def test_retake_and_mute():
    from types import SimpleNamespace as NS
    s = NS(id=1, name="А", att=20, ach=0, exam=None, exam_bonus=0, goal="3", need_all=False, muted=False)
    k = lambda **kw: NS(id=kw.pop("id"), subject_id=1, counts=True, min_points=5, max_points=20, title="КМ", deadline=None, window_end=None, prep="auto", lead=None, **kw)
    ks = [k(id=1, status="missed", got=None, retake=True), k(id=2, status="done", got=30, retake=False)]
    assert secured_ids([s], ks) == set()  # заваленное, но переписываемое, не даёт закрыть дисциплину
    s.muted = True
    assert collect([s], [k(id=3, status="open", got=None, retake=False)], [], False) == []
