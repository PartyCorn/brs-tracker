from datetime import date, datetime

from sqlalchemy import ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

CASCADE = {"ondelete": "CASCADE"}


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(64), unique=True)
    salt: Mapped[str] = mapped_column(String(32))
    pw_hash: Mapped[str] = mapped_column(String(256))
    seen_version: Mapped[str] = mapped_column(String(16), default="", server_default="")  # последняя просмотренная версия «Что нового»


    role: Mapped[str] = mapped_column(String(8), default="user", server_default="user")  # user, admin, owner
    last_seen: Mapped[datetime | None] = mapped_column(default=None)


    party: Mapped[str] = mapped_column(Text, default="", server_default="")  # достижения, JSON


class AuthSession(Base):
    __tablename__ = "sessions"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Semester(Base):
    """Архивный семестр. Текущий нигде не хранится: у его дисциплин, КМ и задач semester_id пустой."""
    __tablename__ = "semesters"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), index=True)
    name: Mapped[str] = mapped_column(String(100))
    archived_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Subject(Base):
    __tablename__ = "subjects"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), index=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(3), default="ЭКЗ")  # ЭКЗ, ЗД, ЗАЧ
    goal: Mapped[str] = mapped_column(String(2), default="4")  # z, 3, 4, 5, 45
    att: Mapped[float] = mapped_column(default=20)  # баллы за посещение
    ach: Mapped[float] = mapped_column(default=0)  # достижения
    exam: Mapped[float | None] = mapped_column(default=None)  # семестровый контроль
    exam_bonus: Mapped[float] = mapped_column(default=0)  # дополнительно
    need_all: Mapped[bool] = mapped_column(default=False, server_default="0")
    color: Mapped[str] = mapped_column(String(7), default="", server_default="")
    muted: Mapped[bool] = mapped_column(default=False, server_default="0")  # не слать про неё уведомления
    pulse_id: Mapped[str] = mapped_column(String(64), default="", server_default="")  # UUID дисциплины в Пульсе
    pulse_pass: Mapped[float | None] = mapped_column(default=None)  # проходной балл (осталось от старых баз)
    pulse_ctl: Mapped[float | None] = mapped_column(default=None)  # текущий контроль по Пульсу
    pulse_url: Mapped[str] = mapped_column(Text, default="", server_default="")  # курс СДО этой дисциплины
    semester_id: Mapped[int | None] = mapped_column(ForeignKey("semesters.id", **CASCADE), default=None, index=True)  # пусто: текущий семестр


class SubjectEvent(Base):
    """Консультация, зачёт или экзамен дисциплины. Дату берёт расписание Пульса, а человек может поправить."""
    __tablename__ = "subject_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", **CASCADE), index=True)
    kind: Mapped[str] = mapped_column(String(8))  # consult, credit, exam
    day: Mapped[date] = mapped_column()
    time: Mapped[str] = mapped_column(String(5), default="", server_default="")
    room: Mapped[str] = mapped_column(String(60), default="", server_default="")
    auto: Mapped[bool] = mapped_column(default=True, server_default="1")  # из расписания; после правки руками расписание дату не трогает


class Km(Base):
    """Контрольное мероприятие."""
    __tablename__ = "kms"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", **CASCADE), index=True)
    title: Mapped[str] = mapped_column(String(200))
    max_points: Mapped[float] = mapped_column(default=0)
    min_points: Mapped[float] = mapped_column(default=0)  # проходной балл
    got: Mapped[float | None] = mapped_column(default=None)
    window_start: Mapped[date | None] = mapped_column(default=None)  # срок сдачи от
    window_end: Mapped[date | None] = mapped_column(default=None)  # срок сдачи до
    deadline: Mapped[date | None] = mapped_column(default=None)  # когда я хочу сдать
    status: Mapped[str] = mapped_column(String(8), default="open")  # open, done, missed
    counts: Mapped[bool] = mapped_column(default=True)  # учитывать в допуске 75%
    pos: Mapped[int] = mapped_column(default=0)
    wait_since: Mapped[date | None] = mapped_column(default=None)  # с какого дня ждёт оценку
    prep: Mapped[str] = mapped_column(String(8), default="auto", server_default="normal")  # auto, normal, big, class
    lead: Mapped[int | None] = mapped_column(default=None)  # для big: за сколько дней начать
    retake: Mapped[bool] = mapped_column(default=False, server_default="0")  # можно переписать
    pulse_id: Mapped[str] = mapped_column(String(64), default="", server_default="")  # работа СДО в Пульсе
    pulse_url: Mapped[str] = mapped_column(Text, default="", server_default="")  # страница работы в СДО
    grader: Mapped[str] = mapped_column(String(120), default="", server_default="")  # кто проверил в Пульсе
    checked_at: Mapped[datetime | None] = mapped_column(default=None)  # когда поставили оценку
    feedback: Mapped[str] = mapped_column(Text, default="", server_default="")  # комментарий проверяющего
    deadline_auto: Mapped[bool] = mapped_column(default=False, server_default="0")  # «когда я хочу сдать» поставил Пульс по расписанию, а не человек
    semester_id: Mapped[int | None] = mapped_column(ForeignKey("semesters.id", **CASCADE), default=None, index=True)  # как у дисциплины


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), index=True)
    subject_id: Mapped[int | None] = mapped_column(ForeignKey("subjects.id", **CASCADE), default=None)
    km_id: Mapped[int | None] = mapped_column(ForeignKey("kms.id", ondelete="SET NULL"), default=None)
    title: Mapped[str] = mapped_column(String(300))
    start: Mapped[date | None] = mapped_column(default=None)
    deadline: Mapped[date | None] = mapped_column(default=None)
    done: Mapped[bool] = mapped_column(default=False)
    star: Mapped[bool] = mapped_column(default=False)
    note: Mapped[str] = mapped_column(default="")
    prep: Mapped[str] = mapped_column(String(8), default="auto", server_default="normal")  # auto, normal, big, class
    lead: Mapped[int | None] = mapped_column(default=None)
    remind_at: Mapped[str | None] = mapped_column(String(16), default=None)  # местное время YYYY-MM-DDTHH:MM
    event_id: Mapped[int | None] = mapped_column(ForeignKey("subject_events.id", ondelete="SET NULL"), default=None)  # к какому событию дисциплины, срок идёт за его датой
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    semester_id: Mapped[int | None] = mapped_column(ForeignKey("semesters.id", **CASCADE), default=None, index=True)  # как у дисциплины или КМ


class PushSub(Base):
    """Устройство, на которое можно слать push."""
    __tablename__ = "push_subs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), index=True)
    endpoint: Mapped[str] = mapped_column(String(1000), unique=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class NotifPrefs(Base):
    __tablename__ = "notif_prefs"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False)
    digest_time: Mapped[str] = mapped_column(String(5), default="09:00")  # когда присылать сводку
    tz: Mapped[str] = mapped_column(String(64), default="UTC")
    weekends: Mapped[bool] = mapped_column(default=True)  # слать ли сводку в выходные
    skip_secured: Mapped[bool] = mapped_column(default=True)  # молчать про дисциплины с обеспеченной целью
    big_lead: Mapped[int] = mapped_column(default=5)  # за сколько дней начинать большие работы
    evening: Mapped[bool] = mapped_column(default=True, server_default="1")  # вечернее напоминание о завтрашнем
    evening_time: Mapped[str] = mapped_column(String(5), default="20:00", server_default="20:00")


    wait_days: Mapped[int] = mapped_column(default=14, server_default="14")
    overload: Mapped[bool] = mapped_column(default=True, server_default="1")


    mute_until: Mapped[datetime | None] = mapped_column(default=None)  # UTC
    ev_on: Mapped[bool] = mapped_column(default=True, server_default="1")  # напоминать о консультациях, зачётах и экзаменах
    ev_consult: Mapped[bool] = mapped_column(default=True, server_default="1")
    ev_credit: Mapped[bool] = mapped_column(default=True, server_default="1")
    ev_exam: Mapped[bool] = mapped_column(default=True, server_default="1")
    ev_lead: Mapped[str] = mapped_column(String(20), default="7,3,1,0", server_default="7,3,1,0")  # за сколько дней напоминать


class NotifLog(Base):
    """Что уже отправлено, чтобы не слать дважды."""
    __tablename__ = "notif_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), index=True)
    key: Mapped[str] = mapped_column(String(100))
    sent_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Inbox(Base):
    """Лента уведомлений в приложении: всё, что ушло push, остаётся здесь."""
    __tablename__ = "inbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), index=True)
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    kind: Mapped[str] = mapped_column(String(16), default="info", server_default="info")  # grade, digest, evening, ...
    target: Mapped[str] = mapped_column(Text, default="", server_default="")  # JSON: куда вести по нажатию
    read: Mapped[bool] = mapped_column(default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class Secret(Base):
    """Служебные значения, например ключи VAPID."""
    __tablename__ = "secrets"
    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(2000))


class News(Base):
    """Объявление создателя для всех."""
    __tablename__ = "news"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(100))
    body: Mapped[str] = mapped_column(String(1000), default="")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class NewsHidden(Base):
    """Кто какое объявление закрыл."""
    __tablename__ = "news_hidden"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), primary_key=True)
    news_id: Mapped[int] = mapped_column(ForeignKey("news.id", **CASCADE), primary_key=True)


class PulseAccount(Base):
    """Подключение к Пульсу МИРЭА: сессия и правила автосинхронизации."""
    __tablename__ = "pulse_accounts"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", **CASCADE), primary_key=True)
    login: Mapped[str] = mapped_column(String(64), default="", server_default="")  # логин МИРЭА
    session: Mapped[str] = mapped_column(Text, default="", server_default="")  # зашифрованные cookies
    pending: Mapped[str] = mapped_column(Text, default="", server_default="")  # ждём код подтверждения (зашифровано)
    student_id: Mapped[str] = mapped_column(String(64), default="", server_default="")
    status: Mapped[str] = mapped_column(String(16), default="off", server_default="off")  # off, code, ok, error
    message: Mapped[str] = mapped_column(String(500), default="", server_default="")  # что сказать пользователю
    auto: Mapped[bool] = mapped_column(default=True, server_default="1")  # фоновая синхронизация
    scores: Mapped[bool] = mapped_column(default=True, server_default="1")  # обновлять баллы дисциплин
    push_changes: Mapped[bool] = mapped_column(default=True, server_default="1")  # слать push при изменении оценки
    every_min: Mapped[int] = mapped_column(default=60, server_default="60")  # как часто синхронизировать
    links: Mapped[str] = mapped_column(Text, default="", server_default="")  # JSON: что делать с дисциплиной Пульса
    last_seen: Mapped[str] = mapped_column(Text, default="", server_default="")  # JSON: дисциплины последней синхронизации
    last_sync: Mapped[datetime | None] = mapped_column(default=None)
    schedule: Mapped[str] = mapped_column(Text, default="", server_default="")  # JSON: пары на ближайшие недели, см. schedule.py
    sched_at: Mapped[datetime | None] = mapped_column(default=None)  # когда ближние недели расписания брали из Пульса в последний раз
    sched_far_at: Mapped[datetime | None] = mapped_column(default=None)  # то же для дальних недель до конца сессии
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
