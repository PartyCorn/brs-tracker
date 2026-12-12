from datetime import date
from types import SimpleNamespace as NS

from app.pulse_match import match_kms, natural_key, plain_text, same_work, short_title, suggest


def km(title, max_points=10, got=None, status="open", window_end=None):
    return NS(title=title, max_points=max_points, got=got, status=status, window_end=window_end)


def work(title, max_points=10, got=None, due=None):
    return NS(title=title, max_points=max_points, got=got, due=due)


def test_short_title():
    assert short_title("Архитектура вычислительных машин и систем") == "АВМиС"
    assert short_title("Структуры и алгоритмы обработки данных") == "СиАОД"
    assert short_title("Социальная психология и педагогика") == "Социальная психология и педагогика"
    assert short_title("Физическая культура и спорт") == "Физическая культура и спорт"
    assert short_title("Математический анализ. Часть 2") == "Математический анализ. Часть 2"


def test_suggest():
    assert suggest([("p", "Архитектура вычислительных машин и систем")], [(1, "АВМиС")]) == {"p": 1}
    assert suggest([("p", "Физика 2")], [(1, "Физика 1")]) == {}


def test_match_by_points():
    mine = [km("Лаба 1", 5, got=4, status="done"), km("Лаба 2", 5)]
    works = [work("Практическая работа №2", 5), work("Отчёт", 5, got=4)]
    assert match_kms(mine, works) == {1: mine[0]}  # вторая пара расходится по виду работы
    assert match_kms([km("КМ", 5, got=3)], [work("Тест", 5, got=4)]) == {}
    assert match_kms([km("Защита", 20)], [work("Отчёт по проекту", 20, due=date(2026, 12, 1))])


def test_same_work_and_order():
    assert same_work(km("Практика 1", got=8), km("Практическая работа 1", got=8))
    assert not same_work(km("Практика 3", got=8), km("Практическая работа 1", got=8))
    assert sorted(["Работа 10", "Работа 2"], key=natural_key) == ["Работа 2", "Работа 10"]
    assert plain_text("<p>Хорошо&nbsp;сделано</p>") == "Хорошо сделано"
