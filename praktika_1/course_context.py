"""Course prompt context (given dependency, do not edit).

Calendar data lives in ``fixtures/course_week.json``. The shared clock — in
``agent_clock.py`` (env ``AGENT_NOW`` or host ``now()``).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from agent_clock import agent_now_from_env, agent_now_iso

_FIXTURE = Path(__file__).parent / "fixtures" / "course_week.json"


@lru_cache(maxsize=1)
def _fixture() -> dict:
    return json.loads(_FIXTURE.read_text())


def course_week() -> dict[str, str]:
    return dict(_fixture()["course_week"])


def context_block() -> str:
    cw = course_week()
    clock_note = (
        "Fixed for this run via AGENT_NOW."
        if agent_now_from_env()
        else "Default clock for this run (inside the course week)."
    )
    return (
        f"Course calendar week: {cw['start']} .. {cw['end']} "
        f"(Mon–Fri, working hours 09:00–18:00). "
        f"Current date and time for this conversation: {agent_now_iso()}. "
        f"{clock_note} "
        f"Resolve 'today', 'tomorrow', and 'this week' against this clock. "
        f"Participants you can schedule with: supervisor (research advisor), "
        f"teammate (project partner)."
    )


def build_system_prompt(base: str) -> str:
    return f"{base.rstrip()}\n\n{context_block()}"
