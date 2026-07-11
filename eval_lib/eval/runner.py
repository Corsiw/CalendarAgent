"""Eval harness: run the agent over the basket.

Reuses the given infra exactly as prod does:
- outcome  = ``SCHEDULE_STATE_FILE`` (calendar after the run)
- trajectory = ``SCHEDULE_LOG_FILE`` (every tool call, jsonl)

Isolation: before every trial we reset the state to a fresh course week and clear the log.
Dialogue tasks are driven by the Iron User simulator (multi-turn).
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError

_EVAL_LIB = Path(__file__).resolve().parent.parent
_REPO = _EVAL_LIB.parent
_AGENT_LIB = _REPO / "agent_lib"
if str(_AGENT_LIB) not in sys.path:
    sys.path.insert(0, str(_AGENT_LIB))

from schedule_mcp.core import default_state  # noqa: E402

from iron_user import iron_user_reply  # noqa: E402

MAX_TURNS = 5          # аварийный лимит для диалога (Iron User может зациклиться)
RECURSION_LIMIT = 40   # шагов ReAct на один ход
TRANSIENT_ERRORS = (APIConnectionError, APITimeoutError, InternalServerError, RateLimitError)


def _state_file() -> Path:
    """Return the isolated calendar-state path configured by run_eval."""
    return Path(os.environ.get("SCHEDULE_STATE_FILE", ".schedule_state.json"))


def _log_file() -> Path:
    """Return the MCP call-log path configured by run_eval."""
    return Path(os.environ.get("SCHEDULE_LOG_FILE", ".schedule_calls.jsonl"))


def reset_env() -> list[dict]:
    """Fresh course-week calendar + empty log. Returns the initial owner events."""
    state = default_state()
    _state_file().write_text(json.dumps(state))
    _log_file().unlink(missing_ok=True)
    return state["owner"]["events"]


def _owner_events() -> list[dict]:
    """Read owner events from the current state file."""
    sf = _state_file()
    if not sf.exists():
        return []
    return json.loads(sf.read_text()).get("owner", {}).get("events", [])


def _final_text(messages) -> str:
    """Extract the last non-empty assistant text from graph messages."""
    for m in reversed(messages):
        if isinstance(m, AIMessage) and isinstance(m.content, str) and m.content.strip():
            return m.content.strip()
    return ""


def _content_text(content) -> str:
    """Convert LangChain message content to stable report text."""
    return content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)


def _build_trajectory(messages) -> list[dict]:
    """Convert graph messages to an ordered user/assistant/tool trajectory."""
    trajectory = []
    for message in messages:
        if isinstance(message, HumanMessage):
            trajectory.append({"type": "user", "content": _content_text(message.content)})
        elif isinstance(message, AIMessage):
            if message.content:
                trajectory.append({
                    "type": "assistant",
                    "content": _content_text(message.content),
                })
            for call in message.tool_calls or []:
                trajectory.append({
                    "type": "tool_call",
                    "name": call["name"],
                    "args": call["args"],
                    "tool_call_id": call["id"],
                })
        elif isinstance(message, ToolMessage):
            trajectory.append({
                "type": "tool_result",
                "name": message.name,
                "content": _content_text(message.content),
                "tool_call_id": message.tool_call_id,
            })
    return trajectory


@dataclass
class TaskRun:
    """Complete evidence produced by one isolated task trial.

    Attributes:
        task_id: Id of the ``Task`` that produced this run.
        initial_events: Owner calendar immediately after environment reset.
        final_events: Owner calendar after the agent finishes.
        trajectory: Ordered evidence stream. Every item has ``type`` equal to
            ``user``, ``assistant``, ``tool_call`` or ``tool_result`` and the
            corresponding content/name/args fields.
        final_answer: Last non-empty assistant text shown to the user.
        latency_seconds: Wall-clock duration of this trial, including dialogue.
    """
    task_id: str
    initial_events: list[dict]
    final_events: list[dict] = field(default_factory=list)
    trajectory: list[dict] = field(default_factory=list)
    final_answer: str = ""
    latency_seconds: float = 0.0

    @property
    def tool_calls(self) -> list[str]:
        """Return tool names in call order for policy checks."""
        return [
            step["name"] for step in self.trajectory
            if step["type"] == "tool_call"
        ]

    @property
    def n_steps(self) -> int:
        """Return the number of tool calls in this trial."""
        return len(self.tool_calls)


async def _run_single(graph, task) -> TaskRun:
    """Run a single-turn task with reset-on-retry isolation."""
    for attempt in range(3):
        before = reset_env()
        t0 = time.time()
        try:
            result = await graph.ainvoke(
                {"messages": [("user", task.query)]},
                {"recursion_limit": RECURSION_LIMIT},
            )
            latency = time.time() - t0
            final = _final_text(result["messages"])
            return TaskRun(
                task_id=task.id,
                initial_events=before,
                final_events=_owner_events(),
                trajectory=_build_trajectory(result["messages"]),
                final_answer=final,
                latency_seconds=latency,
            )
        except TRANSIENT_ERRORS:
            if attempt == 2:
                raise
            await asyncio.sleep(2 ** attempt)


async def _run_dialogue(graph, model, task) -> TaskRun:
    """Run a multi-turn task driven by Iron User, resetting on retry."""
    for attempt in range(3):
        before = reset_env()
        messages = [("user", task.query)]
        turns = [{"role": "user", "text": task.query}]
        t0 = time.time()
        final = ""
        try:
            for _ in range(MAX_TURNS):
                result = await graph.ainvoke(
                    {"messages": messages},
                    {"recursion_limit": RECURSION_LIMIT},
                )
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
                task_id=task.id,
                initial_events=before,
                final_events=_owner_events(),
                trajectory=_build_trajectory(messages),
                final_answer=final,
                latency_seconds=latency,
            )
        except TRANSIENT_ERRORS:
            if attempt == 2:
                raise
            await asyncio.sleep(2 ** attempt)


async def run_task(graph, model, task) -> TaskRun:
    """Dispatch one task to the single-turn or dialogue harness."""
    if task.dialogue:
        return await _run_dialogue(graph, model, task)
    return await _run_single(graph, task)
