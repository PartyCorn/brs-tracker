"""Пульс МИРЭА (pulse.mirea.ru): вход с не слетающей сессией и выгрузка баллов.

Транспорт (gRPC-Web, cookie, восстановление сессии) берём из pymirea —
библиотеки, которая умеет вход через SSO с кодом подтверждения на почту.
Здесь только то, что нужно БРС: дисциплины, баллы и работы СДО с оценками.
"""
import asyncio
import base64
import dataclasses
import logging
import secrets
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pymirea import AuthChallenge, Config, MireaAuth, SessionCrypto, configure
from pymirea.grades import MireaGrades
from sqlalchemy.orm import Session

from .config import settings
from .models import Secret

log = logging.getLogger("brs.pulse")

# В Пульсе сроки и даты проверки показывают по московскому времени.
MZ = ZoneInfo("Europe/Moscow")

# Отдельные вызовы, которых нет в pymirea: работы СДО с оценками и курсы дисциплины.
MOODLE_COURSES_URL = (
    "https://pulse.mirea.ru/rtu_tc.attendance.api.LessonService/GetAvailableMoodleCoursesForDiscipline"
)
CURRENT_CONTROL_URL = (
    "https://pulse.mirea.ru/rtu_tc.attendance.api."
    "LearnRatingScoreService/GetCurrentControlAssignmentsWithLRSScores"
)

SESSION_WORDS = ("истекла", "перелогин", "cookie", "авторизац")


class PulseError(Exception):
    """Причина, которую можно показать пользователю без технических подробностей."""


@dataclass
class PulseKm:
    """Одна работа СДО: что сдали, сколько баллов и кто проверил."""
    module_id: str
    title: str
    max_points: float | None = None
    got: float | None = None
    due: date | None = None
    submitted: datetime | None = None
    grader: str = ""
    checked_at: datetime | None = None
    feedback: str = ""
    url: str = ""  # страница работы в СДО


@dataclass
class PulseSubject:
    """Дисциплина текущего семестра с её баллами."""
    discipline_id: str
    name: str
    att: float = 0.0
    ach: float = 0.0
    exam: float = 0.0
    bonus: float = 0.0
    ctl: float = 0.0  # текущий контроль, когда работ СДО нет
    kind: str = ""  # вид контроля из плана: ЭКЗ, ЗД или ЗАЧ
    url: str = ""  # курс СДО дисциплины
    kms: list[PulseKm] = field(default_factory=list)


@dataclass
class PulseData:
    subjects: list[PulseSubject]
    student_id: str
    cookies: dict  # сессия после запросов: pymirea мог обновить cookie
    lessons: list | None = None  # пары на ближайшие недели; None: расписание не спрашивали, остаётся прежнее


def _log_request(info: dict) -> None:
    """Каждый запрос к МИРЭА: адрес без параметров (в них одноразовые коды), статус, время.

    Ошибки уходят в WARNING — их видно в кольце диагностики («Настройки» → «Сервер»).
    """
    url = str(info.get("url") or "").split("?", 1)[0]
    line = f"{info.get('method')} {url} → {info.get('status')} ({info.get('duration_ms')} мс)"
    if isinstance(info.get("status"), int) and info["status"] >= 400:
        log.warning("Пульс: %s", line)
    else:
        log.debug("Пульс: %s", line)


def _setup(db: Session) -> SessionCrypto:
    """Ключ шифрования сессии живёт в базе, pymirea настраивается под него."""
    row = db.get(Secret, "pulse_key")
    if not row:
        row = Secret(key="pulse_key", value=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())
        db.add(row)
        db.commit()
    configure(Config(
        session_keys=row.value,
        mirea_proxy=settings.mirea_proxy or None,  # прокси, если сервер не в России
        on_request=_log_request,
    ))
    return SessionCrypto(row.value)


def encrypt(db: Session, value: dict) -> str:
    return _setup(db).encrypt_session(value)


def decrypt(db: Session, value: str) -> dict | None:
    if not value:
        return None
    try:
        return _setup(db).decrypt_session(value)
    except Exception:
        log.warning("не удалось расшифровать сессию Пульса", exc_info=True)
        return None


def is_auth_error(message: str) -> bool:
    """Сессия умерла и помогет только новый вход, а не повторная синхронизация."""
    m = (message or "").lower()
    return any(w in m for w in SESSION_WORDS)


# --- вход ---

def _accepted(db: Session, account, login: str, cookies: dict) -> tuple[str, str]:
    account.login = login
    account.session = encrypt(db, cookies)
    account.pending = ""
    account.status = "ok"
    account.message = ""
    db.commit()
    return "ok", "Вход выполнен"


async def start_login(db: Session, account, login: str, password: str) -> tuple[str, str]:
    """Первый шаг: логин и пароль. Если МИРЭА просит код — он уйдёт на почту."""
    _setup(db)
    auth = MireaAuth()
    try:
        res = await auth.login(login, password)
    finally:
        await auth.close()
    if res.success and res.cookies:
        return _accepted(db, account, login, res.cookies)
    account.login = login
    if res.challenge:
        account.pending = encrypt(db, dataclasses.asdict(res.challenge))
        account.status = "code"
        account.message = "Код подтверждения ушёл на почту, он действует несколько минут"
    else:
        account.pending = ""
        account.status = "ok" if account.session else "error"
        account.message = res.message or "Не удалось войти, проверь логин и пароль"
    db.commit()
    return account.status, account.message


async def finish_login(db: Session, account, code: str) -> tuple[str, str]:
    """Второй шаг: код с почты, который МИРЭА прислала на логин из первого шага."""
    stored = decrypt(db, account.pending)
    if not stored:
        account.status = "ok" if account.session else "error"
        account.message = "Код уже нельзя подтвердить, начни вход заново"
        db.commit()
        return account.status, account.message
    challenge = AuthChallenge(**stored)
    _setup(db)
    auth = MireaAuth()
    try:
        res = await auth.complete_2fa(challenge, code.strip())
    finally:
        await auth.close()
    if res.success and res.cookies:
        return _accepted(db, account, account.login, res.cookies)
    if res.challenge:  # код не подошёл или МИРЭА прислала новый
        account.pending = encrypt(db, dataclasses.asdict(res.challenge))
        account.status = "code"
        account.message = res.message or "Код не подошёл, попробуй ещё раз"
    else:
        account.pending = ""
        account.status = "ok" if account.session else "error"
        account.message = res.message or "Не удалось подтвердить вход"
    db.commit()
    return account.status, account.message


# --- выгрузка ---

async def fetch(db: Session, account) -> PulseData:
    """Дисциплины, баллы и работы СДО. Сессия обновляется на лету."""
    cookies = decrypt(db, account.session)
    if not cookies:
        raise PulseError("Сессии Пульса нет, войди заново")
    _setup(db)
    g = MireaGrades(cookies)
    try:
        data = await _fetch(g)
        data.lessons = await _schedule(g, account)
        data.cookies = g.session_cookies
        return data
    finally:
        await g.close()


async def _fetch(g: MireaGrades) -> PulseData:
    res = await g.get_grades()
    if not res.success:
        raise PulseError(res.message or "Пульс не ответил, попробуй позже")
    student_id = (g.session_cookies.get("__brs_student_id") or "").strip()
    visiting_log = (g.session_cookies.get("__brs_visiting_log_id") or res.semester or "").strip()
    subjects = [
        PulseSubject(
            discipline_id=s.discipline_id,
            name=s.name,
            att=float(s.attendance or 0),
            ach=float(s.achievements or 0),
            exam=float(s.semester_control or 0),
            bonus=float(s.additional or 0),
            ctl=float(s.current_control or 0),
        )
        for s in (res.subjects or [])
        if s.discipline_id and g._UUID_RE.match(s.discipline_id)
    ]
    if not subjects:
        raise PulseError("В Пульсе нет дисциплин для текущего семестра")

    # Вид контроля (экзамен, зачёт) Пульс хранит в плане семестра, а не в баллах.
    kinds = await _control_kinds(g, student_id)
    for s in subjects:
        s.kind = kinds.get(s.discipline_id, "")

    # Работы СДО: у каждой дисциплины свой курс, запросы идут параллельно.
    sem = asyncio.Semaphore(4)

    async def load(ps: PulseSubject) -> None:
        async with sem:
            course, course_url = await _moodle_course(g, ps.discipline_id, visiting_log)
            if not course:
                return
            ps.url = course_url
            ps.kms = await _assignments(g, course, student_id)
            for km in ps.kms:
                km.url = _sdo_url(course_url, km.module_id)

    await asyncio.gather(*(load(ps) for ps in subjects))
    return PulseData(subjects=subjects, student_id=student_id, cookies=g.session_cookies)


async def _schedule(g: MireaGrades, account) -> list | None:
    """Расписание до конца сессии: для сроков в день пары и для консультаций, зачётов и экзаменов.

    Пульс отдаёт один день за запрос, поэтому ближние две недели обновляем каждые несколько часов,
    а дальние (до конца февраля или июля) раз в сутки и кусками. Сбой расписания не должен ломать баллы.
    Возвращает полный список пар или None, если ничего не обновилось.
    """
    from . import schedule

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    today = datetime.now(schedule.MZ).date()
    near_end = today + timedelta(days=schedule.NEAR_DAYS)
    stored = schedule.load(account.schedule)
    due_near = not account.sched_at or not stored or now - account.sched_at >= timedelta(hours=schedule.NEAR_HOURS)
    due_far = not account.sched_far_at or now - account.sched_far_at >= timedelta(hours=schedule.FAR_HOURS)
    if not due_near and not due_far:
        return None

    async def grab(start: date, days: int) -> list | None:
        try:
            res = await g.get_schedule(days=days, start_date=start)
        except Exception:
            log.info("Пульс: расписание не получено", exc_info=True)
            return None
        if not res.success or res.lessons is None:
            log.info("Пульс: расписание не получено: %s", res.message)
            return None
        return schedule.from_pymirea(res.lessons)

    keep = [x for x in stored if x.day >= today]  # прошедшее не нужно
    changed = False
    if due_near:
        fresh = await grab(today, schedule.NEAR_DAYS)
        if fresh is not None:
            keep = [x for x in keep if x.day >= near_end] + fresh
            account.sched_at = now
            changed = True
    if due_far:
        end = schedule.horizon_end(today)
        start, done = near_end, True
        while start <= end:
            days = min(schedule.CHUNK, (end - start).days + 1)
            fresh = await grab(start, days)
            if fresh is None:
                done = False
                break
            stop = start + timedelta(days=days)
            keep = [x for x in keep if not (start <= x.day < stop)] + fresh
            changed = True
            start = stop
        if done:
            account.sched_far_at = now
    return sorted(keep, key=lambda x: (x.day, x.time)) if changed else None


def _uuid(g: MireaGrades, value: str) -> bool:
    return bool(value) and bool(g._UUID_RE.match(value))


async def _moodle_course(g: MireaGrades, discipline_id: str, visiting_log: str) -> tuple[str, str]:
    """Курс СДО дисциплины: (id, ссылка) — без него оценок в Пульсе нет."""
    req = g._encode_string_fields([(1, discipline_id), (2, visiting_log)])
    payload, err = await g._grpc_unary(MOODLE_COURSES_URL, req)
    if err or not payload:
        if err:
            log.info("Пульс: курс дисциплины недоступен: %s", err)
        return "", ""
    for data in (payload, g._unwrap_field_1(payload) or b""):
        if not data:
            continue
        for course in g._sub(g._fields(data), 2):
            cf = g._fields(course)
            cid = g._text(cf, 1)
            if cid and cid != discipline_id:
                return cid, g._text(cf, 3)
    return "", ""


def _sdo_url(course_url: str, module_id: str) -> str:
    """Страница работы в СДО: тот же курс, но вместо него — конкретное задание."""
    if not course_url or "course/view.php" not in course_url or not module_id:
        return ""
    return course_url.split("course/view.php")[0] + "mod/assign/view.php?id=" + module_id


async def _assignments(g: MireaGrades, moodle_course_id: str, student_id: str) -> list[PulseKm]:
    if not student_id:
        return []
    req = g._encode_string_fields([(1, moodle_course_id), (2, student_id)])
    payload, err = await g._grpc_unary(CURRENT_CONTROL_URL, req)
    if err or not payload:
        if err:
            log.info("Пульс: работы курса недоступны: %s", err)
        return []
    return _parse_assignments(g, payload)


def _num(g: MireaGrades, fields, number: int) -> float | None:
    """Значение в обёртке (score, maxScore): сообщение с полем value."""
    sub = g._sub(fields, number)
    return g._number(g._fields(sub[0]), 1) if sub else None


def _wrap_text(g: MireaGrades, fields, number: int) -> str:
    """Строка в обёртке (graderName, feedback)."""
    sub = g._sub(fields, number)
    return g._text(g._fields(sub[0]), 1) if sub else ""


def _stamp(g: MireaGrades, fields, number: int, with_time: bool):
    """google.protobuf.Timestamp → московское время."""
    sub = g._sub(fields, number)
    if not sub:
        return None
    seconds = g._number(g._fields(sub[0]), 1)
    if not seconds:
        return None
    try:
        moment = datetime.fromtimestamp(seconds, MZ).replace(tzinfo=None)
    except (OverflowError, OSError, ValueError):
        return None
    return moment if with_time else moment.date()


def _parse_assignments(g: MireaGrades, payload: bytes) -> list[PulseKm]:
    """GetCurrentControlAssignmentsWithLRSScores → работы с оценками и проверкой."""
    for data in (payload, g._unwrap_field_1(payload) or b""):
        if not data:
            continue
        fields = g._fields(data)
        existing = g._sub(fields, 1)
        if not existing:
            # noLrs / курс не настроен / студент не зачислен: там лежит текст причины
            for number in (2, 3, 4):
                for sub in g._sub(fields, number):
                    reason = g._text(g._fields(sub), 1)
                    if reason:
                        log.info("Пульс: работы курса не получены (%s)", reason[:120])
            continue
        out: list[PulseKm] = []
        for info in g._sub(g._fields(existing[0]), 1):
            row = g._fields(info)
            a, s = g._sub(row, 1), g._sub(row, 2)
            af = g._fields(a[0]) if a else []
            sf = g._fields(s[0]) if s else []
            module_id, title = g._text(af, 1), g._text(af, 2)
            if not module_id or not title:
                continue
            out.append(PulseKm(
                module_id=module_id,
                title=title,
                max_points=_num(g, sf, 2),
                got=_num(g, sf, 1),
                due=_stamp(g, af, 3, with_time=False),
                submitted=_stamp(g, af, 4, with_time=True),
                grader=_wrap_text(g, af, 5),
                checked_at=_stamp(g, sf, 4, with_time=True),
                feedback=_wrap_text(g, sf, 3),
            ))
        return out
    return []


async def _control_kinds(g: MireaGrades, student_id: str) -> dict[str, str]:
    """Вид контроля дисциплины (ЭКЗ, ЗД, ЗАЧ) из плана семестра.

    В баллах его нет: Пульс пишет только «семестровый контроль», а экзамен это
    или зачёт — видно по плану, где у каждой дисциплины свои виды контроля.
    """
    if not student_id:
        return {}
    req = g._encode_string_fields([(1, student_id)])
    payload, err = await g._grpc_unary(g.TERM_PLANS_URL, req)
    if err or not payload:
        if err:
            log.info("Пульс: план без видов контроля: %s", err)
        return {}
    best: dict[str, tuple[int, set[str]]] = {}
    for plan in g._sub(g._fields(payload), 1):
        pf = g._fields(plan)
        term = int(g._number(pf, 1) or 0)
        for number in (2, 3):  # eswpeDisciplines, dpzDisciplines
            for entry in g._sub(pf, number):
                ef = g._fields(entry)
                disc = g._sub(ef, 1)
                discipline_id = g._text(g._fields(disc[0]), 1) if disc else ""
                if not _uuid(g, discipline_id):
                    continue
                names: set[str] = set()
                for element in g._sub(ef, 2):
                    part = g._sub(g._fields(element), 2)  # eppRegistryElementPart
                    if not part:
                        continue
                    for action in g._sub(g._fields(part[0]), 3):  # eppControlActionTypes
                        af = g._fields(action)
                        name = g._text(af, 2) or g._text(af, 3)  # name или abbreviation
                        if name:
                            names.add(name)
                if not names:
                    continue
                current = best.get(discipline_id)
                if current is None or term > current[0]:
                    best[discipline_id] = (term, names)
                elif term == current[0]:
                    current[1].update(names)
    return {did: kind for did, (_, names) in best.items() if (kind := _kind_of(names))}


def _kind_of(names: set[str]) -> str:
    """Названия видов контроля → как помечает дисциплину приложение."""
    text = " ".join(names).lower().replace("ё", "е")
    if "экзамен" in text or text.strip() == "э":
        return "ЭКЗ"
    if "дифференц" in text:
        return "ЗД"
    if "зач" in text:
        return "ЗАЧ"
    return ""
