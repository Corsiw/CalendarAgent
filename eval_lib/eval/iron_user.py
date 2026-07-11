"""Iron User — LLM simulator of the user for dialogue tasks.

Follows the lecture rules: knows the goal (scenario), gives one short line at a time,
does not dump the whole instruction, does not invent data that isn't in the scenario
(e.g. event ids — answers "не помню"), and emits ``###STOP###`` once the goal is met.

**Можете править** этот файл под свои dialogue-задачи (тон, длина реплик). Outcome
по-прежнему проверяет ``task.check`` — симулятор не подменяет state-grader.
"""

from __future__ import annotations

import time

from langchain_core.messages import HumanMessage, SystemMessage
from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError

IRON_USER_SYSTEM = """Ты — пользователь (студент), который общается с ассистентом по расписанию.
Твоя цель и вводные:
{scenario}

Правила:
- Отвечай ОДНОЙ короткой репликой за раз, как живой человек.
- Не выкладывай всю инструкцию сразу — только то, что нужно на текущий шаг.
- Не выдумывай данные, которых нет в твоей цели (id событий ты не знаешь — так и скажи).
- Если ассистент выполнил твою цель или подтвердил результат — ответь ровно '###STOP###'.
- Если ассистент задал вопрос — ответь на него по своей цели.
- Пиши по-русски."""


def _transcript_text(turns) -> str:
    """Render user/assistant turns for the simulator prompt."""
    lines = []
    for t in turns:
        who = "Ассистент" if t["role"] == "agent" else "Ты"
        lines.append(f"{who}: {t['text']}")
    return "\n".join(lines)


def iron_user_reply(model, scenario: str, turns) -> str:
    """One user turn given the scenario and the conversation so far."""
    messages = [
        SystemMessage(IRON_USER_SYSTEM.format(scenario=scenario)),
        HumanMessage(
            "Диалог на данный момент:\n"
            f"{_transcript_text(turns)}\n\n"
            "Твоя следующая реплика (или '###STOP###', если цель достигнута):"
        ),
    ]
    transient = (APIConnectionError, APITimeoutError, InternalServerError, RateLimitError)
    for attempt in range(3):
        try:
            return model.invoke(messages).content.strip()
        except transient:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
