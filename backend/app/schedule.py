"""Расписание из Пульса: зачётная неделя, сессия и срок «хочу сдать» в день пары.

Чистые правила без сети и базы, как в pulse_match.py. Пары хранятся списком словарей
{"d": "2026-12-22", "t": "10:40", "n": "Физика", "k": "ПР"} в PulseAccount.schedule.
Пульс отдаёт расписание по одному дню за запрос, поэтому ближние недели обновляем часто,
а дальние, до конца сессии, раз в сутки. Если расписание кончилось раньше срока,
двухнедельный цикл (чётная и нечётная недели) повторяется.
"""
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .pulse_match import name_score

MZ = ZoneInfo("Europe/Moscow")
NEAR_DAYS = 14  # ближние недели: обновляем часто
NEAR_HOURS = 6
FAR_HOURS = 24  # дальние недели до конца сессии: раз в сутки
CHUNK = 14  # дальние недели берём кусками, чтобы сбой одного не терял остальные
CYCLE = 14  # чётная и нечётная недели
RECENT = 3  # сколько дней после события оно ещё остаётся в списке


def horizon_end(today: date) -> date:
    """Конец сессии: осенью до конца февраля, весной до середины июля."""
    if today.month >= 8:
        return date(today.year + 1, 2, 28)
    if today.month <= 2:
        return date(today.year, 2, 28)
    return date(today.year, 7, 15)


@dataclass
class Lesson:
    day: date
    time: str
    name: str
    kind: str = ""


def from_pymirea(lessons) -> list[Lesson]:
    """ScheduleLesson из pymirea → пары по московскому времени."""
    out = []
    for item in lessons or []:
        if not item.start_epoch or not item.name:
            continue
        try:
            at = datetime.fromtimestamp(item.start_epoch, MZ)
        except (OverflowError, OSError, ValueError):
            continue
        out.append(Lesson(at.date(), at.strftime("%H:%M"), item.name.strip(), (item.lesson_type or "").strip()))
    return out


def dump(lessons: list[Lesson]) -> str:
    return json.dumps([{"d": x.day.isoformat(), "t": x.time, "n": x.name, "k": x.kind} for x in lessons], ensure_ascii=False)


def load(raw: str) -> list[Lesson]:
    try:
        return [Lesson(date.fromisoformat(x["d"]), x.get("t", ""), x["n"], x.get("k", "")) for x in json.loads(raw or "[]")]
    except (ValueError, KeyError, TypeError):
        return []


REGULAR = {"пр", "лек", "лк", "лаб", "лр", "сз", "семинар", "практика", "практическое", "лекция", "лабораторная"}  # обычные пары


def kind_of(lesson: Lesson) -> str:
    """consult, course, exam, credit или пусто: по виду занятия и названию.

    Пульс присылает вид занятия строкой (ПР, ЛЕК, ЛАБ, а у контроля что-то вроде «Экзамен»),
    точных названий мы не знаем, поэтому смотрим на корни слов. Курсовая работа это не зачёт,
    даже если защита идёт как «зачёт с оценкой»: у неё свой вид. Обычные пары по курсовой
    (вид ПР и подобные) событиями не считаем, иначе она «наступала» бы каждую неделю.
    """
    text = f"{lesson.kind} {lesson.name}".lower().replace("ё", "е")
    code = lesson.kind.strip().lower().replace("ё", "е")
    if "консульт" in text or code in ("конс", "кон", "кнс"):
        return "consult"
    if "курсов" in text or code in ("кр", "кп"):
        return "course" if code not in REGULAR or "защит" in text else ""
    if "экзамен" in text or code in ("экз", "э"):
        return "exam"
    if "зач" in text or code in ("зач", "зд", "зо"):
        return "credit"
    return ""


def _candidates(name: str) -> list[str]:
    """Какие названия дисциплины могут прятаться в названии занятия.

    «Курсовая работа (Фронтенд-разработка)», «Защита курсового проекта по дисциплине Фронтенд»,
    «Фронтенд-разработка. Консультация»: берём целиком, то, что в скобках, и хвост после «по дисциплине».
    """
    out = [name]
    out += re.findall(r"[\(\[]([^\)\]]+)[\)\]]", name)
    tail = re.split(r"по дисциплине|по предмету|по курсу", name, maxsplit=1, flags=re.IGNORECASE)
    if len(tail) == 2:
        out.append(tail[1])
    cleaned = re.sub(r"(курсов\w+\s+(работ\w+|проект\w*)|защит\w+|консультаци\w+|экзамен\w*|зач[её]т\w*)", " ", name, flags=re.IGNORECASE)
    out.append(re.sub(r"[\s,.:;\-–—]+$|^[\s,.:;\-–—]+", "", cleaned))
    return [x.strip() for x in out if x and x.strip()]


def belongs(lesson: Lesson, names: list[str]) -> bool:
    """Занятие этой дисциплины: названия совпадают, очень похожи или одно входит в другое."""
    for cand in _candidates(lesson.name):
        for n in names:
            if name_score(cand, n) > 0:
                return True
            a, b = norm_plain(cand), norm_plain(n)
            if min(len(a), len(b)) >= 6 and (a in b or b in a):
                return True
    return False


def norm_plain(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower().replace("ё", "е")).strip()


def pick_event(lessons: list[Lesson], names: list[str], kind: str, today: date) -> Lesson | None:
    """Ближайшее событие дисциплины этого вида; только что прошедшее (до 3 дней) ещё считается, давнее нет."""
    mine = sorted((x for x in lessons if kind_of(x) == kind and belongs(x, names) and x.day >= today - timedelta(days=RECENT)), key=lambda x: (x.day, x.time))
    return mine[0] if mine else None


def class_days(lessons: list[Lesson], names: list[str]) -> set[date]:
    """Дни, когда у дисциплины есть обычные пары (без консультаций, зачётов и экзаменов)."""
    return {x.day for x in lessons if not kind_of(x) and belongs(x, names)}


def class_day_before(days: set[date], due: date, today: date, fetched_until: date) -> date | None:
    """Последний день пары в промежутке [сегодня, срок].

    За пределом полученного расписания двухнедельный цикл повторяем вперёд.
    """
    pool = {d for d in days if today <= d <= due}
    if due > fetched_until:
        for d in days:
            n = 0
            while True:
                n += 1
                nxt = d + timedelta(days=CYCLE * n)
                if nxt > due:
                    break
                if nxt > fetched_until and nxt >= today:
                    pool.add(nxt)
    return max(pool) if pool else None
