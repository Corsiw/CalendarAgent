"""Eval harness: run the agent over the basket.

Reuses the given infra exactly as prod does:
- outcome  = ``SCHEDULE_STATE_FILE`` (calendar after the run)
- trajectory = ``SCHEDULE_LOG_FILE`` (every tool call, jsonl)

Isolation: before every trial we reset the state to a fresh course week and clear the log.
Dialogue tasks are driven by the Iron User simulator (multi-turn).
"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.messages import AIMessage

_EVAL_LIB = Path(__file__).resolve().parent.parent
_REPO = _EVAL_LIB.parent
_AGENT_LIB = _REPO / "agent_lib"
if str(_AGENT_LIB) not in sys.path:
    sys.path.insert(0, str(_AGENT_LIB))

from schedule_mcp.core import default_state  # noqa: E402

from iron_user import iron_user_reply  # noqa: E402

MAX_TURNS = 5          # аварийный лимит для диалога (Iron User может зациклиться)
RECURSION_LIMIT = 40   # шагов ReAct на один ход


def _state_file() -> Path:
    return Path(os.environ.get("SCHEDULE_STATE_FILE", ".schedule_state.json"))


def _log_file() -> Path:
    return Path(os.environ.get("SCHEDULE_LOG_FILE", ".schedule_calls.jsonl"))


def reset_env() -> list[dict]:
    """Fresh course-week calendar + empty log. Returns the initial owner events."""
    state = default_state()
    _state_file().write_text(json.dumps(state))
    _log_file().unlink(missing_ok=True)
    return state["owner"]["events"]


def _owner_events() -> list[dict]:
    sf = _state_file()
    if not sf.exists():
        return []
    return json.loads(sf.read_text()).get("owner", {}).get("events", [])


def _trajectory() -> list[dict]:
    lf = _log_file()
    if not lf.exists():
        return []
    return [json.loads(line) for line in lf.read_text().splitlines() if line.strip()]


def _final_text(messages) -> str:
    for m in reversed(messages):
        if isinstance(m, AIMessage) and isinstance(m.content, str) and m.content.strip():
            return m.content.strip()
    return ""


@dataclass
class TaskRun:
    task_id: str
    events_before: list[dict]
    events_after: list[dict] = field(default_factory=list)
    trajectory: list[dict] = field(default_factory=list)   # [{name, args}]
    turns: list[dict] = field(default_factory=list)         # [{role, text}]
    final_text: str = ""
    latency_s: float = 0.0

    @property
    def tool_calls(self) -> list[str]:
        return [c["name"] for c in self.trajectory]

    @property
    def n_steps(self) -> int:
        return len(self.trajectory)


async def _run_single(graph, task) -> TaskRun:
    before = reset_env()
    t0 = time.time()
    result = await graph.ainvoke(
        {"messages": [("user", task.query)]}, {"recursion_limit": RECURSION_LIMIT}
    )
    latency = time.time() - t0
    final = _final_text(result["messages"])
    return TaskRun(
        task_id=task.id, events_before=before, events_after=_owner_events(),
        trajectory=_trajectory(),
        turns=[{"role": "user", "text": task.query}, {"role": "agent", "text": final}],
        final_text=final, latency_s=latency,
    )


async def _run_dialogue(graph, model, task) -> TaskRun:
    before = reset_env()
    messages = [("user", task.query)]
    turns = [{"role": "user", "text": task.query}]
    t0 = time.time()
    final = ""
    for _ in range(MAX_TURNS):
        result = await graph.ainvoke({"messages": messages}, {"recursion_limit": RECURSION_LIMIT})
        messages = result["messages"]
        final = _final_text(messages)
        turns.append({"role": "agent", "text": final})
        reply = iron_user_reply(model, task.scenario, turns)
        if "###STOP###" in reply or not reply.strip():
            break
        messages = list(messages) + [("user", reply)]
        turns.append({"role": "user", "text": reply})
    latency = time.time() - t0
    return TaskRun(
        task_id=task.id, events_before=before, events_after=_owner_events(),
        trajectory=_trajectory(), turns=turns, final_text=final, latency_s=latency,
    )


async def run_task(graph, model, task) -> TaskRun:
    if task.dialogue:
        return await _run_dialogue(graph, model, task)
    return await _run_single(graph, task)
