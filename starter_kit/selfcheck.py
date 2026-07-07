"""Local self-check — a quick sanity loop before you submit.

This is NOT the grader. Scenarios use the fixed course week 2026-07-13 .. 2026-07-17.
It runs a few scenarios against your agent and prints, for each: the tools your agent
called (trajectory), the resulting calendar (outcome), and the final reply. The calendar
is reset before every scenario.

    python selfcheck.py
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from langchain_core.messages import AIMessage

from agent import make_graph

SCENARIOS = [
    "What times am I free on 2026-07-13?",
    "Book a 30-min 'Study' on 2026-07-13 in a free slot.",
    "Find a 30-min slot with my supervisor on 2026-07-14 and book 'Thesis sync'.",
    "Book 'Reading' on 2026-07-15 at 10:00, then move it 30 minutes later.",
]

STATE_FILE = Path(os.environ.get("SCHEDULE_STATE_FILE", ".schedule_state.json"))
LOG_FILE = Path(os.environ.get("SCHEDULE_LOG_FILE", ".schedule_calls.jsonl"))


def _reset() -> None:
    STATE_FILE.unlink(missing_ok=True)
    LOG_FILE.unlink(missing_ok=True)


async def main() -> None:
    graph = await make_graph()
    for prompt in SCENARIOS:
        _reset()
        result = await graph.ainvoke({"messages": [("user", prompt)]})
        calls = [
            (c["name"], c["args"])
            for m in result["messages"]
            if isinstance(m, AIMessage)
            for c in (m.tool_calls or [])
        ]
        final = ""
        for m in reversed(result["messages"]):
            if isinstance(m, AIMessage) and isinstance(m.content, str) and m.content.strip():
                final = m.content
                break
        events = (
            json.loads(STATE_FILE.read_text()).get("owner", {}).get("events")
            if STATE_FILE.exists()
            else []
        )
        print("USER: ", prompt)
        print("  tools:  ", calls)
        print("  events: ", events)
        print("  agent:  ", final.strip()[:200])
        print()
    _reset()


if __name__ == "__main__":
    asyncio.run(main())
