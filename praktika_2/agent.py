"""ВАШ АГЕНТ для ДЗ2 — тот, которого вы оцениваете.

Скопируйте сюда своего агента из ДЗ1 (praktika_1/agent.py) — eval гоняет ровно этот
`make_graph` (принцип «тот же агент, что в проде»). Ничего нового писать не нужно: цель
ДЗ2 — не улучшить агента вслепую, а построить eval, найти по нему слабые места и уже
осознанно поправить агента (и показать before/after числами).

Контракт: функция называется `make_graph`, async, возвращает готовый граф.
Общий код (`model.py`, `tools_loader.py`, `schedule_mcp/`) не меняем.
"""

from __future__ import annotations

from langchain.agents import create_agent

from course_context import build_system_prompt
from model import build_model
from tools_loader import load_tools

# TODO: замените на свой промпт из ДЗ1.
BASE_PROMPT = """TODO: вставьте сюда BASE_PROMPT вашего агента из ДЗ1."""
SYSTEM_PROMPT = build_system_prompt(BASE_PROMPT)


async def make_graph():
    tools = await load_tools()
    # TODO: соберите агента так же, как в ДЗ1.
    raise NotImplementedError(
        "Скопируйте сюда make_graph из вашего ДЗ1, например:\n"
        "    return create_agent(build_model(), tools, system_prompt=SYSTEM_PROMPT)"
    )
