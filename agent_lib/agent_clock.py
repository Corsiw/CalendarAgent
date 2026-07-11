"""Shared agent clock (given dependency, do not edit).

Read by ``course_context.py`` (system prompt) and ``schedule_mcp/server.py`` (state).

``AGENT_NOW`` format — ISO 8601 date-time without spaces, for example:

- ``2026-07-15T10:00:00``
- ``2026-07-15T10:00:00+03:00`` (with explicit offset)

If ``AGENT_NOW`` is **not** set, the clock uses the host's current time — but only when
that falls inside the fixed course week; otherwise it falls back to the start of the
course week, so "today"/"this week" resolve to days that actually have data. The course
eval sets a fixed value so all runs share the same clock; see README → «Фиксированная неделя».
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

_FIXTURE = Path(__file__).parent / "fixtures" / "course_week.json"


def _course_week() -> dict[str, str]:
    return json.loads(_FIXTURE.read_text())["course_week"]


def agent_now() -> datetime:
    raw = os.environ.get("AGENT_NOW")
    if raw:
        return datetime.fromisoformat(raw)
    now = datetime.now().astimezone()
    week = _course_week()
    if week["start"] <= now.date().isoformat() <= week["end"]:
        return now
    return datetime.fromisoformat(f"{week['start']}T09:00:00").astimezone()


def agent_now_iso() -> str:
    return agent_now().replace(microsecond=0).isoformat()


def agent_now_from_env() -> bool:
    return bool(os.environ.get("AGENT_NOW"))
