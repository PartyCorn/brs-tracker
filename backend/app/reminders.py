"""Какие напоминания нужны на сегодня. Чистые функции без БД и без отправки."""
import math
from dataclasses import dataclass
from datetime import date

from .prep import guess

THR = {"3": 40, "4": 60, "5": 80}  # как CFG.thr на фронтенде
WORK = 0.75


@dataclass
class Item:
    label: str
    due: date
    prep: str  # уже определённое: normal, big, class
    lead: int | None
    kind: str = ""  # km или task, чтобы кнопки в уведомлении знали, к чему относятся
    ref: int = 0


def _ok(k) -> bool:
    return k.status != "wait" and k.got is not None and k.got >= k.min_points


def _bad(k) -> bool:
    return k.status == "missed" or (k.status != "wait" and k.got is not None and not _ok(k))


def _retake(k) -> bool:
    """Завалено, но можно переписать: пока не считается потерянным."""
    return bool(getattr(k, "retake", False)) and _bad(k)


def _failed(k) -> bool:
    return _bad(k) and not _retake(k)


def secured_ids(subjects, kms) -> set[int]:
    """Дисциплины, где допуск и цель уже обеспечены (как stats.secured на фронтенде)."""
    out = set()
    for s in subjects:
        ks = [k for k in kms if k.subject_id == s.id]
        w = [k for k in ks if k.counts]
        passed = sum(1 for k in w if k.status == "done" and not _bad(k))
        need = math.ceil(len(w) * WORK - 1e-9)
        total = s.att + s.ach + (s.exam or 0) + s.exam_bonus + sum(k.got or 0 for k in ks if _ok(k))
        thr = THR["4" if s.goal == "45" else "3" if s.goal == "z" else s.goal]
        pending = any(k.status == "wait" or k.status == "open" and k.got is None or _retake(k) for k in ks)
        if passed >= need and round(total, 2) >= thr and not (getattr(s, "need_all", False) and pending):
            out.add(s.id)
    return out


def collect(subjects, kms, tasks, skip_secured: bool = True) -> list[Item]:
    """Открытые КМ и задачи со сроком. Если у КМ есть своя задача, берём задачу."""
    names = {s.id: s.name for s in subjects}
    quiet = secured_ids(subjects, kms) if skip_secured else set()
    quiet |= {s.id for s in subjects if getattr(s, "muted", False)}  # заглушённые дисциплины молчат всегда
    open_tasks = [t for t in tasks if not t.done and t.deadline]
    linked = {t.km_id for t in tasks if t.km_id and not t.done}
    label = lambda sid, title: f"{title} ({names[sid][:18]})" if sid in names else title
    km_by_id = {k.id: k for k in kms}
    out = []
    for k in kms:
        due = k.deadline or k.window_end
        if (k.status == "open" and k.got is None or _retake(k)) and due and k.id not in linked and k.subject_id not in quiet:
            out.append(Item(label(k.subject_id, k.title), due, guess(k.prep, k.title, k.max_points), k.lead, "km", k.id))
    for t in open_tasks:
        if t.subject_id not in quiet:
            km = km_by_id.get(t.km_id)  # у задачи от КМ баллы берём у КМ
            out.append(Item(label(t.subject_id, t.title), t.deadline, guess(t.prep, km.title if km else t.title, km.max_points if km else None), t.lead, "task", t.id))
    return out


def days_word(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return "день"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "дня"
    return "дней"


def _join(names: list[str], cap: int = 3) -> str:
    extra = len(names) - cap
    return "; ".join(names[:cap]) + (f" и ещё {extra}" if extra > 0 else "")


OVERDUE_DAYS = 7  # про просроченное напоминаем неделю, дальше молчим


def build_digest(items: list[Item], today: date, default_lead: int = 5) -> tuple[str, str] | None:
    """Утренняя сводка: заголовок и текст. None, если сказать нечего."""
    now, tomorrow, big, late = [], [], [], []
    for it in sorted(items, key=lambda i: i.due):
        n = (it.due - today).days
        name = it.label + (" (на паре)" if it.prep == "class" else "")
        if n == 0:
            now.append(name)
        elif n == 1:
            tomorrow.append(name)
        elif -OVERDUE_DAYS <= n < 0:
            late.append(f"{it.label}, {-n} {days_word(-n)} назад")
        elif it.prep == "big" and 2 <= n <= (it.lead or default_lead):
            # каждый день, пока идёт подготовка: так большую работу трудно забыть
            big.append(f"{it.label}, через {n} {days_word(n)}")
    parts = (("Сегодня", now), ("Завтра", tomorrow), ("Большие работы", big), ("Просрочено", late))
    lines = [(t, v) for t, v in parts if v]
    if not lines:
        return None
    title = f"Сегодня сдать: {len(now)}" if now else f"Завтра сдать: {len(tomorrow)}" if tomorrow else "Большие работы в процессе" if big else "Есть просроченное"
    return title, "\n".join(f"{t}: {_join(v)}" for t, v in lines)


def build_evening(items: list[Item], today: date) -> tuple[str, str] | None:
    """Вечернее напоминание: что сдавать завтра и какая большая работа уже на носу."""
    tomorrow, soon = [], []
    for it in sorted(items, key=lambda i: i.due):
        n = (it.due - today).days
        if n == 1:
            tomorrow.append(it.label + (" (на паре)" if it.prep == "class" else ""))
        elif n in (2, 3) and it.prep == "big":
            soon.append(f"{it.label}, через {n} {days_word(n)}")
    if not tomorrow and not soon:
        return None
    lines = [(t, v) for t, v in (("Завтра", tomorrow), ("Большое скоро", soon)) if v]
    title = f"Завтра сдать: {len(tomorrow)}" if tomorrow else "Большая работа на носу"
    return title, "\n".join(f"{t}: {_join(v)}" for t, v in lines)


def build_ask(it: Item, n: int) -> tuple[str, str]:
    """Через n дней после срока: сдал или нет."""
    when = "вчера" if n == 1 else f"{n} {days_word(n)} назад"
    return "Ну что, сдал?", f"{it.label}: срок был {when}."


EVENT_NAMES = {"consult": "Консультация", "credit": "Зачёт", "course": "Курсовая", "exam": "Экзамен"}
EXAM_MAX = 40  # как CFG.exam на фронтенде


def need_points(subject, kms, kind: str) -> str:
    """Сколько баллов нужно на экзамене или зачёте, чтобы закрыть цель. Для консультации и сданного контроля пусто."""
    if kind in ("consult", "course") or subject.exam is not None:  # курсовая оценивается отдельно
        return ""
    ctl = sum(k.got or 0 for k in kms if k.subject_id == subject.id and _ok(k))
    thr = THR["4" if subject.goal == "45" else "3" if subject.goal == "z" else subject.goal]
    need = math.ceil(round(thr - (subject.att + subject.ach + subject.exam_bonus + ctl), 2) - 1e-9)
    what = "на экзамене" if kind == "exam" else "на зачёте"
    if need <= 0:
        return "Для цели баллов уже хватает"
    if need > EXAM_MAX:
        return f"Цель уже недостижима: нужно {need}, а максимум {EXAM_MAX}"
    return f"Для цели нужно {need} из {EXAM_MAX} {what}"


def build_event_alert(kind: str, name: str, day: date, time: str, room: str, today: date, need: str) -> tuple[str, str]:
    """Уведомление перед консультацией, зачётом или экзаменом."""
    n = (day - today).days
    when = "сегодня" if n == 0 else "завтра" if n == 1 else f"через {n} {days_word(n)}"
    place = ", ".join(x for x in (day.strftime("%d.%m"), time, room) if x)
    return f"{EVENT_NAMES[kind]} {when}", " ".join(x for x in (f"{name}: {place}.", need) if x)
