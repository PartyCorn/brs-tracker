from datetime import date, datetime
from typing import Annotated, Literal

import json

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, computed_field, field_validator

from .prep import guess

Kind = Literal["ЭКЗ", "ЗД", "ЗАЧ"]
Goal = Literal["z", "3", "4", "5", "45"]
Status = Literal["open", "done", "missed", "wait"]
Prep = Literal["auto", "normal", "big", "class"]
LocalDateTime = Field(None, pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")


# баллы всегда в пределах 0..1000
Points = Annotated[float, AfterValidator(lambda v: min(max(v, 0), 1000) if v == v else 0)]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Credentials(BaseModel):
    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=4, max_length=128)
    code: str = Field("", max_length=64)


class Party(BaseModel):
    awards: list[Annotated[str, Field(max_length=20)]] = Field(default=[], max_length=100)
    closed: list[int] = Field(default=[], max_length=500)


class UserOut(BaseModel):
    party: Party | None = None
    login: str
    admin: bool = False
    owner: bool = False
    seen_version: str = ""


class PasswordIn(BaseModel):
    old: str = Field(max_length=128)
    new: str = Field(min_length=4, max_length=128)


class SeenIn(BaseModel):
    version: str = Field(max_length=16)


class AdminUser(ORM):
    id: int
    login: str
    role: str
    last_seen: datetime | None


class SubjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: Kind = "ЭКЗ"
    goal: Goal = "4"
    att: Points = 20
    ach: Points = 0
    exam: Points | None = None
    exam_bonus: Points = 0
    need_all: bool = False
    color: str = Field("", pattern=r"^(#[0-9a-fA-F]{6}|none)?$")  # none: всегда без цвета
    muted: bool = False


class SubjectOut(SubjectIn, ORM):
    id: int
    pulse_id: str = ""  # связана с Пульсом МИРЭА
    pulse_ctl: float | None = None  # текущий контроль по Пульсу
    pulse_url: str = ""  # курс СДО


class KmIn(BaseModel):
    subject_id: int
    title: str = Field(min_length=1, max_length=200)
    max_points: Points = 0
    min_points: Points = 0
    got: Points | None = None
    window_start: date | None = None
    window_end: date | None = None
    deadline: date | None = None
    status: Status = "open"
    counts: bool = True
    pos: int = 0
    prep: Prep = "auto"
    lead: int | None = Field(None, ge=1, le=60)
    retake: bool = False


class KmOut(KmIn, ORM):
    id: int
    pulse_id: str = ""  # связана с Пульсом МИРЭА
    pulse_url: str = ""  # страница работы в СДО
    deadline_auto: bool = False  # срок «хочу сдать» поставлен по расписанию
    grader: str = ""  # кто проверил
    checked_at: datetime | None = None  # когда проверил
    feedback: str = ""  # комментарий проверяющего
    wait_since: date | None = None  # с какого дня ждёт оценку

    @computed_field
    @property
    def prep_eff(self) -> Literal["normal", "big", "class"]:
        """Что получится после автоопределения."""
        return guess(self.prep, self.title, self.max_points)


class TaskIn(BaseModel):
    subject_id: int | None = None
    km_id: int | None = None
    title: str = Field(min_length=1, max_length=300)
    start: date | None = None
    deadline: date | None = None
    done: bool = False
    star: bool = False
    note: str = Field("", max_length=5000)
    prep: Prep = "auto"
    lead: int | None = Field(None, ge=1, le=60)
    remind_at: str | None = LocalDateTime
    event_id: int | None = None  # консультация, зачёт или экзамен дисциплины


class TaskOut(TaskIn, ORM):
    id: int
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def prep_eff(self) -> Literal["normal", "big", "class"]:
        return guess(self.prep, self.title, None)


class OrderIn(BaseModel):
    ids: list[int]


EventKind = Literal["consult", "credit", "course", "exam"]


class EventIn(BaseModel):
    subject_id: int
    kind: EventKind
    day: date
    time: str = Field("", pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")
    room: str = Field("", max_length=60)


class EventOut(EventIn, ORM):
    id: int
    auto: bool = True  # дата из расписания Пульса


class DataOut(BaseModel):
    subjects: list[SubjectOut]
    kms: list[KmOut]
    tasks: list[TaskOut]
    events: list[EventOut] = []


class PrefsIn(BaseModel):
    enabled: bool = False
    digest_time: str = Field("09:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    tz: str = Field("UTC", max_length=64)
    weekends: bool = True
    skip_secured: bool = True
    big_lead: int = Field(5, ge=2, le=30)
    evening: bool = True
    evening_time: str = Field("20:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


    wait_days: int = Field(14, ge=0, le=60)
    overload: bool = True
    ev_on: bool = True  # консультации, зачёты и экзамены
    ev_consult: bool = True
    ev_credit: bool = True
    ev_exam: bool = True
    ev_lead: str = Field("7,3,1,0", pattern=r"^\d{1,2}(,\d{1,2}){0,5}$")  # за сколько дней напомнить

    @field_validator("ev_lead")
    @classmethod
    def _lead(cls, v: str) -> str:
        return ",".join(str(n) for n in sorted({int(x) for x in v.split(",")}, reverse=True))


class PrefsOut(PrefsIn):
    devices: int = 0
    mute_until: datetime | None = None


class MuteIn(BaseModel):
    hours: int = Field(ge=0, le=720)


class PushKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class PushSubIn(BaseModel):
    endpoint: str = Field(max_length=1000)
    keys: PushKeys


class EndpointIn(BaseModel):
    endpoint: str = Field(max_length=1000)


class ActIn(BaseModel):
    """Кнопка в уведомлении."""
    kind: Literal["km", "task"]
    id: int
    action: Literal["done", "snooze"]
    src: Literal["ask", "remind"] = "ask"


class PulseLoginIn(BaseModel):
    """Вход в Пульс МИРЭА: сначала логин и пароль, потом код с почты."""
    login: str = Field(min_length=3, max_length=64)
    password: str = Field("", max_length=128)
    code: str = Field("", max_length=32)


class PulsePrefsIn(BaseModel):
    auto: bool = True
    scores: bool = True
    push_changes: bool = True
    every_min: int = Field(60, ge=15, le=1440)


class PulseDisciplineOut(BaseModel):
    """Дисциплина Пульса из последней синхронизации и что с ней делать."""
    id: str
    name: str
    short: str  # как назвать, если создавать новую
    kms: int = 0  # сколько работ СДО нашёл Пульс
    ctl: float = 0  # текущий контроль
    url: str = ""  # курс СДО
    link: str = ""  # "" — ещё не выбрано, skip или id своей дисциплины строкой
    suggest: str = "new"  # что предложить, пока не выбрано: new или id похожей дисциплины


class PulseChoice(BaseModel):
    id: str = Field(min_length=1, max_length=64)  # дисциплина Пульса
    link: str = Field(max_length=32)  # new, skip или id своей дисциплины
    name: str = Field("", max_length=200)  # название новой


class PulseResolveIn(BaseModel):
    choices: list[PulseChoice] = Field(min_length=1, max_length=100)


class PulseOut(BaseModel):
    status: str = "off"  # off, code, ok, error
    need_code: bool = False
    login: str = ""
    message: str = ""
    auto: bool = True
    scores: bool = True
    push_changes: bool = True
    every_min: int = 60
    last_sync: datetime | None = None
    subjects: int = 0  # сколько дисциплин связано
    kms: int = 0  # сколько КМ связано
    disciplines: list[PulseDisciplineOut] = []  # что видел Пульс в прошлый раз
    hidden_kms: int = 0  # работы СДО, удалённые из КМ: обратно сами не вернутся


class InboxOut(ORM):
    id: int
    title: str
    body: str
    kind: str
    target: dict = {}
    read: bool
    created_at: datetime

    @field_validator("target", mode="before")
    @classmethod
    def _parse(cls, v):
        return json.loads(v) if isinstance(v, str) and v else (v or {})


class InboxListOut(BaseModel):
    items: list[InboxOut]
    unread: int


class InboxReadIn(BaseModel):
    ids: list[int] = Field(default=[], max_length=200)
    all: bool = False


class SemesterOut(BaseModel):
    id: int
    name: str
    archived_at: datetime
    subjects: int = 0
    kms: int = 0


class SemesterIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
