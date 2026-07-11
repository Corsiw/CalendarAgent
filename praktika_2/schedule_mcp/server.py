"""Schedule mock tools as an MCP server over stdio (given dependency, do not edit).

Your agent connects to it automatically (see tools_loader.py). Scheduling logic
lives in core.py; this file adds the file-backed state, the call log and the
flaky-write injection.

State is stored in SCHEDULE_STATE_FILE so it survives between tool calls; delete it
to reset. On a fresh start the calendar is loaded from SCHEDULE_FIXTURE (if set) or
a prefilled default. Every call is appended to SCHEDULE_LOG_FILE (jsonl) — that is
the trajectory the grader reads.

The calendar is prefilled for a **fixed course week** (2026-07-13 .. 2026-07-17, Mon–Fri).
The owner already has a busy week and two other people (``supervisor``, ``teammate``) have
their own schedules. Dates outside the course week are rejected. Read before you write.

Tools: get_availability, list_events, create_event, update_event, delete_event.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from agent_clock import agent_now_iso

from core import (
    availability,
    create_event as _create_event,
    default_state,
    delete_event as _delete_event,
    flaky_error,
    list_events as _list_events,
    load_fixture,
    update_event as _update_event,
)

STATE_FILE = Path(os.environ.get("SCHEDULE_STATE_FILE", ".schedule_state.json"))
LOG_FILE = Path(os.environ.get("SCHEDULE_LOG_FILE", ".schedule_calls.jsonl"))
FIXTURE = os.environ.get("SCHEDULE_FIXTURE")
FLAKY_RATE = float(os.environ.get("SCHEDULE_FLAKY_RATE", "0") or "0")
FLAKY_SEED = os.environ.get("SCHEDULE_FLAKY_SEED", "0")

mcp = FastMCP("schedule")


def _stamp_clock(state: dict) -> dict:
    state["agent_now"] = agent_now_iso()
    return state


def _load() -> dict:
    if STATE_FILE.exists():
        state = json.loads(STATE_FILE.read_text())
    elif FIXTURE and Path(FIXTURE).exists():
        state = load_fixture(Path(FIXTURE).read_text())
    else:
        state = default_state()
    return _stamp_clock(state)


def _save(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state))


def _log(name: str, args: dict) -> None:
    with LOG_FILE.open("a") as f:
        f.write(json.dumps({"name": name, "args": args}) + "\n")


def _flaky(state: dict) -> str | None:
    counter = state.get("_writes", 0)
    state["_writes"] = counter + 1
    return flaky_error(FLAKY_RATE, FLAKY_SEED, counter)


@mcp.tool()
def get_availability(date: str, attendees: list[str] | None = None) -> list[str] | str:
    """Return free 30-min slot start times for a date, taking existing events into
    account. If ``attendees`` is given (e.g. ["supervisor"]), return only slots free
    for you *and* every listed person. Date YYYY-MM-DD."""
    _log("get_availability", {"date": date, "attendees": attendees})
    return availability(_load(), date, attendees)


@mcp.tool()
def list_events(date: str) -> list[dict] | str:
    """List your booked events for a date; each event includes its id. Date YYYY-MM-DD."""
    _log("list_events", {"date": date})
    return _list_events(_load(), date)


@mcp.tool()
def create_event(
    title: str, date: str, start: str, end: str, attendees: list[str] | None = None
) -> str:
    """Book an event and return its id. Fails if it is outside working hours, conflicts
    with an existing event, or a listed attendee is busy. Times HH:MM, date YYYY-MM-DD."""
    _log("create_event", {"title": title, "date": date, "start": start, "end": end, "attendees": attendees})
    state = _load()
    err = _flaky(state)
    if err:
        _save(state)
        return err
    result = _create_event(state, title, date, start, end, attendees)
    _save(state)
    return result


@mcp.tool()
def update_event(
    event_id: str,
    new_date: str | None = None,
    new_start: str | None = None,
    new_end: str | None = None,
    new_title: str | None = None,
    new_attendees: list[str] | None = None,
) -> str:
    """Reschedule, rename or re-invite a booked event, identified by its id (from
    create_event or list_events). Pass only the fields to change. Times HH:MM,
    dates YYYY-MM-DD."""
    _log(
        "update_event",
        {"event_id": event_id, "new_date": new_date, "new_start": new_start,
         "new_end": new_end, "new_title": new_title, "new_attendees": new_attendees},
    )
    state = _load()
    err = _flaky(state)
    if err:
        _save(state)
        return err
    result = _update_event(state, event_id, new_date, new_start, new_end, new_title, new_attendees)
    _save(state)
    return result


@mcp.tool()
def delete_event(event_id: str) -> str:
    """Delete a booked event by its id (from create_event or list_events)."""
    _log("delete_event", {"event_id": event_id})
    state = _load()
    result = _delete_event(state, event_id)
    _save(state)
    return result


if __name__ == "__main__":
    mcp.run()
