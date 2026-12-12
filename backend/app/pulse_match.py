"""Чистые правила сопоставления с Пульсом: названия дисциплин, пары КМ ↔ работы СДО, порядок.

Здесь нет базы и сети, поэтому правила легко проверить тестами.
"""
import html
import re
from difflib import SequenceMatcher

PREPOSITIONS = frozenset(
    "в во на с со по к ко у о об обо от до для из за над под без между при про через".split()
)
CONJUNCTIONS = frozenset("и а но или".split())
# «(часть 2)», «. Часть 2», « II» в конце — не слова названия, а номер части
_TAIL = re.compile(r"(\s*[\(\[].*|[\s,.:]+(?:часть|ч\.)\s*[\dIVX]+\.?|\s+(?:\d+|[IVX]+))$", re.IGNORECASE)
_KINDS = (
    ("lab", r"\bлаб"),
    ("practice", r"\bпракт|\bпр\b|\bпз\b"),
    ("test", r"\bтест"),
    ("control", r"\bконтрольн|\bкр\b|\bк/р"),
    ("course", r"\bкурсов"),
    ("talk", r"\bколлокв"),
    ("home", r"\bдомашн|\bдз\b"),
)


def norm(text: str) -> str:
    """Название для сравнения: регистр, пробелы, ё и всё в скобках не мешают."""
    flat = " ".join((text or "").split()).lower().replace("ё", "е")
    return re.sub(r"[\(\[].*$", "", flat).strip() or flat


def short_title(name: str) -> str:
    """Короткое имя для новой дисциплины из Пульса.

    Сокращаем, только если значимых слов (не предлогов и не союзов) четыре и больше:
    «Архитектура вычислительных машин и систем» → «АВМиС».
    """
    full = " ".join((name or "").split())
    base, tail = full, ""
    while found := _TAIL.search(base):
        tail = found.group(0) + tail
        base = base[: found.start()]
    words = [w for w in (re.sub(r"^\W+|\W+$", "", x) for x in base.split()) if w]
    meaningful = [w for w in words if w.lower() not in PREPOSITIONS | CONJUNCTIONS]
    if len(meaningful) < 4:
        return full
    letters = "".join(
        w.lower() if w.lower() in CONJUNCTIONS else "" if w.lower() in PREPOSITIONS else w[0].upper()
        for w in words
    )
    tail = tail.strip(" ,.:")
    return f"{letters} {tail}" if tail else letters


def name_score(own: str, pulse_name: str) -> float:
    """Насколько своя дисциплина похожа на дисциплину Пульса, 0 — не похожа."""
    a, b = norm(own), norm(pulse_name)
    if a == b:
        return 1.0
    squeezed = a.replace(" ", "").replace(".", "")
    words = [w for w in re.findall(r"\w+", b) if w not in PREPOSITIONS]
    initials = "".join(w if w in CONJUNCTIONS else w[0] for w in words)
    bare = "".join(w[0] for w in words if w not in CONJUNCTIONS)
    if len(squeezed) >= 2 and squeezed in (initials, bare):
        return 0.95
    # «Физика 1» и «Физика 2» похожи буквами, но это разные предметы
    if re.findall(r"\d+", own) != re.findall(r"\d+", pulse_name):
        return 0.0
    ratio = SequenceMatcher(None, a, b).ratio()
    return ratio if ratio >= 0.85 else 0.0


def suggest(pulse: list[tuple[str, str]], own: list[tuple[int, str]]) -> dict[str, int]:
    """Кому из своих дисциплин предложить связь: {id Пульса: id дисциплины}, без повторов."""
    pairs = sorted(
        ((name_score(title, name), pid, sid) for pid, name in pulse for sid, title in own),
        key=lambda x: -x[0],
    )
    out: dict[str, int] = {}
    for score, pid, sid in pairs:
        if score > 0 and pid not in out and sid not in out.values():
            out[pid] = sid
    return out


def _number(title: str) -> int | None:
    found = re.findall(r"\d+", norm(title))
    return int(found[-1]) if found else None


def _kind(title: str) -> str:
    text = norm(title)
    return next((kind for kind, pattern in _KINDS if re.search(pattern, text)), "")


def km_score(km, pk) -> float | None:
    """Та же ли это работа. None — нет. km: КМ приложения, pk: работа СДО.

    Название совпало — это она. Иначе обязаны сходиться баллы: максимум,
    а если оценка есть с обеих сторон, то и она.
    """
    if norm(km.title) == norm(pk.title):
        return 100.0
    if not pk.max_points or abs((km.max_points or 0) - pk.max_points) > 0.01:
        return None
    graded = km.got is not None and pk.got is not None and km.status != "wait"
    if graded and abs(km.got - pk.got) > 0.01:
        return None
    a, b = _number(km.title), _number(pk.title)
    ka, kb = _kind(km.title), _kind(pk.title)
    if not graded and ((a and b and a != b) or (ka and kb and ka != kb)):
        return None
    score = 10.0 + SequenceMatcher(None, norm(km.title), norm(pk.title)).ratio() * 10
    if graded:
        score += 20
    if a and b:
        score += 15 if a == b else -12
    if ka and kb:
        score += 10 if ka == kb else -10
    if pk.due and km.window_end == pk.due:
        score += 8
    return score


def match_kms(kms: list, works: list) -> dict[int, object]:
    """Пары «номер работы в works → КМ»: сначала самые уверенные, каждая КМ один раз."""
    pairs = []
    for i, pk in enumerate(works):
        for j, km in enumerate(kms):
            score = km_score(km, pk)
            if score is not None:
                pairs.append((-score, i, j))
    out: dict[int, object] = {}
    used: set[int] = set()
    for _, i, j in sorted(pairs):
        if i not in out and j not in used:
            out[i] = kms[j]
            used.add(j)
    return out


def same_work(manual, imported) -> bool:
    """Уверенный дубль: КМ, заведённая руками, и такая же, добавленная Пульсом раньше."""
    if norm(manual.title) == norm(imported.title):
        return True
    if not imported.max_points or abs((manual.max_points or 0) - imported.max_points) > 0.01:
        return False
    a, b = _number(manual.title), _number(imported.title)
    ka, kb = _kind(manual.title), _kind(imported.title)
    if (a and b and a != b) or (ka and kb and ka != kb):
        return False
    if manual.got is not None and imported.got is not None:
        return abs(manual.got - imported.got) < 0.01
    return bool(a and a == b and ka and ka == kb)


def natural_key(title: str) -> list:
    """Алфавитный порядок, в котором «Работа 2» стоит раньше «Работа 10»."""
    text = " ".join((title or "").split()).lower().replace("ё", "е")
    return [(1, int(p), "") if p.isdigit() else (0, 0, p) for p in re.split(r"(\d+)", text) if p]


def plain_text(value: str) -> str:
    """Комментарий из СДО приходит с HTML-разметкой."""
    text = re.sub(r"(?i)<br\s*/?>|</(p|div|li)>", "\n", value or "")
    text = html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", "", text)).replace("\xa0", " ")
    return re.sub(r"\n\s*\n+", "\n", text).strip()
