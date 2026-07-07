"""Course clock and prompt context (given dependency, do not edit).

The mock calendar uses a fixed week in ``fixtures/course_week.json``. For relative
phrases ("today", "tomorrow") the agent needs a fixed "now" too — default Wednesday
10:00 of that week. The grader and ``selfcheck`` rely on the same default; override
with ``AGENT_NOW`` only if you experiment locally.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

_FIXTURE = Path(__file__).parent / "fixtures" / "course_week.json"


@lru_cache(maxsize=1)
def _fixture() -> dict:
    return json.loads(_FIXTURE.read_text())


def agent_now() -> str:
    return os.environ.get("AGENT_NOW") or _fixture()["agent_now"]


def course_week() -> dict[str, str]:
    return dict(_fixture()["course_week"])


def context_block() -> str:
    cw = course_week()
    return (
        f"Course calendar week: {cw['start']} .. {cw['end']} "
        f"(Mon–Fri, working hours 09:00–18:00). "
        f"Current date and time for this conversation: {agent_now()}. "
        f"Resolve 'today', 'tomorrow', and 'this week' against this clock, not the real date. "
        f"Participants you can schedule with: supervisor (research advisor), "
        f"teammate (project partner)."
    )


def build_system_prompt(base: str) -> str:
    return f"{base.rstrip()}\n\n{context_block()}"
