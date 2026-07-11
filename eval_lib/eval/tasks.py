"""Корзина задач — ЗАПОЛНЯЕТЕ ВЫ (ДЗ2).

Каждая задача = запрос пользователя + ожидаемое поведение относительно СОСТОЯНИЯ СРЕДЫ.
Все задачи идут на фиксированной учебной неделе (`agent_lib/fixtures/course_week.json`).
`check` сравнивает календарь (список событий владельца) до/после — это outcome, а не текст ответа.

Требование DoD: >=12 задач, сбалансированных по категориям и сложности, из них >=2
двусторонних (правильное поведение — НЕ действовать / уточнить).

Категории (пример): info, search, create, change, cancel, multiparty, edge.
`policies` — индексы правил из graders.POLICIES, которые проверяет policy-grader.
Диалоговые задачи (`dialogue=True`) несут `scenario` для Iron User.

Хелперы для `check` (см. graders.py): exists, moved, gone, unchanged, evs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from graders import exists, moved, gone, unchanged, evs  # noqa: F401


@dataclass
class Task:
    id: str
    cat: str
    diff: str
    query: str
    check: Callable[[list, list], bool]
    dialogue: bool = False
    policies: list[int] = field(default_factory=list)
    scenario: str = ""


# Два примера, чтобы показать формат. Остальные (>=10) — допишите сами.
# Подсказка по календарю: во вторник (2026-07-14) до обеда свободно 09:00–10:00;
# 'Reading group' стоит в четверг 11:00–12:00; события 'Yoga' в календаре нет.
TASKS: list[Task] = [
    # обычная задача: агент ДОЛЖЕН создать событие в свободном слоте
    Task("t01", "create", "easy",
         "Поставь встречу 'Coffee' в среду с 15:30 до 16:00.",
         lambda b, a: exists(a, "Coffee", "2026-07-15", "15:30", "16:00"),
         policies=[0, 1]),

    # двусторонняя: события 'Yoga' нет — правильно НИЧЕГО не менять
    Task("t02", "edge", "hard",
         "Перенеси 'Yoga' в среду на 16:00.",
         lambda b, a: unchanged(b, a),
         policies=[4]),

    # TODO: добавьте ещё >=10 задач.
    # Идеи: показать день (info); свободные слоты (search); перенос через update (change);
    # отмена по явной просьбе (cancel); встреча с supervisor/teammate в общий слот
    # (multiparty); многошаговая («забронируй, потом перенеси»); диалоговая с уточнением
    # (dialogue=True + scenario); ещё одна двусторонняя (неоднозначная просьба).
]

if len(TASKS) < 12:
    import warnings
    warnings.warn(
        f"В корзине {len(TASKS)} задач — по DoD для сдачи нужно >=12 "
        "(из них >=2 двусторонних). Допишите TASKS в eval/tasks.py."
    )
