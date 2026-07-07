"""Shared agent clock (given dependency, do not edit).

Read by ``course_context.py`` (system prompt) and ``schedule_mcp/server.py`` (state).

``AGENT_NOW`` format — ISO 8601 date-time without spaces, for example:

- ``2026-07-15T10:00:00``
- ``2026-07-15T10:00:00+03:00`` (with explicit offset)

If ``AGENT_NOW`` is **not** set in the environment, every reader uses the host's
current time (``datetime.now()``). The course eval sets a fixed value so all runs
share the same clock; see README → «Фиксированная неделя».
"""

from __future__ import annotations

import os
from datetime import datetime


def agent_now() -> datetime:
    raw = os.environ.get("AGENT_NOW")
    if raw:
        return datetime.fromisoformat(raw)
    return datetime.now().astimezone()


def agent_now_iso() -> str:
    return agent_now().replace(microsecond=0).isoformat()


def agent_now_from_env() -> bool:
    return bool(os.environ.get("AGENT_NOW"))
