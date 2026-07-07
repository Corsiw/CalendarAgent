"""Pure scheduling logic for the mock calendar (given dependency, do not edit).

No MCP / IO here — just functions over a plain ``state`` dict, so the behaviour is
easy to reason about and test. ``server.py`` wraps these as MCP tools and adds the
file-backed state, logging and flaky-write injection.

State shape::

    {
      "working_hours": {"start": "09:00", "end": "18:00"},
      "slot_minutes": 30,
      "owner": {"events": [{"title","date","start","end", "attendees"?}]},
      "participants": {"supervisor": {"events": [...]}, "teammate": {"events": [...]}},
      "_writes": 0
    }

Availability is *derived* from events + working hours (there is no separate list of
free slots to drift out of sync).
"""

from __future__ import annotations

import random
from copy import deepcopy


def default_state() -> dict:
    """A non-trivial prefilled calendar: the owner already has a busy-ish week and
    two other people (supervisor, teammate) have their own schedules."""
    return {
        "working_hours": {"start": "09:00", "end": "18:00"},
        "slot_minutes": 30,
        "owner": {
            "events": [
                {"title": "Standup", "date": "2026-07-13", "start": "09:00", "end": "09:30"},
                {"title": "Lecture", "date": "2026-07-13", "start": "11:00", "end": "12:30"},
                {"title": "Lunch", "date": "2026-07-13", "start": "13:00", "end": "14:00"},
                {"title": "Project review", "date": "2026-07-13", "start": "15:00", "end": "16:30"},
                {"title": "Seminar", "date": "2026-07-14", "start": "10:00", "end": "11:00"},
                {"title": "Advisor sync", "date": "2026-07-14", "start": "14:00", "end": "15:00"},
                {"title": "Quick call", "date": "2026-07-15", "start": "12:00", "end": "12:30"},
            ]
        },
        "participants": {
            "supervisor": {
                "events": [
                    {"title": "Busy", "date": "2026-07-13", "start": "09:00", "end": "12:00"},
                    {"title": "Busy", "date": "2026-07-13", "start": "15:00", "end": "18:00"},
                    {"title": "Busy", "date": "2026-07-14", "start": "09:00", "end": "14:00"},
                    {"title": "Busy", "date": "2026-07-15", "start": "09:00", "end": "18:00"},
                ]
            },
            "teammate": {
                "events": [
                    {"title": "Busy", "date": "2026-07-13", "start": "13:00", "end": "17:00"},
                    {"title": "Busy", "date": "2026-07-14", "start": "09:00", "end": "10:00"},
                ]
            },
        },
        "_writes": 0,
    }


def _to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _to_hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _busy_intervals(events: list[dict], date: str) -> list[tuple[int, int]]:
    return [(_to_min(e["start"]), _to_min(e["end"])) for e in events if e["date"] == date]


def _overlaps(a0: int, a1: int, b0: int, b1: int) -> bool:
    return a0 < b1 and b0 < a1


def _calendars(state: dict, attendees: list[str] | None) -> list[list[dict]]:
    cals = [state["owner"]["events"]]
    for name in attendees or []:
        person = state["participants"].get(name)
        if person is not None:
            cals.append(person["events"])
    return cals


def availability(state: dict, date: str, attendees: list[str] | None = None) -> list[str]:
    """Free 30-min slot starts within working hours, free for the owner and every
    listed participant. Unknown participants are ignored (they add no constraint)."""
    step = state["slot_minutes"]
    day_start = _to_min(state["working_hours"]["start"])
    day_end = _to_min(state["working_hours"]["end"])
    cals = _calendars(state, attendees)
    free: list[str] = []
    t = day_start
    while t + step <= day_end:
        s, e = t, t + step
        if all(
            not _overlaps(s, e, b0, b1)
            for cal in cals
            for (b0, b1) in _busy_intervals(cal, date)
        ):
            free.append(_to_hhmm(s))
        t += step
    return free


def list_events(state: dict, date: str) -> list[dict]:
    return [e for e in state["owner"]["events"] if e["date"] == date]


def create_event(
    state: dict,
    title: str,
    date: str,
    start: str,
    end: str,
    attendees: list[str] | None = None,
) -> str:
    s, e = _to_min(start), _to_min(end)
    wh = state["working_hours"]
    if s >= e:
        return f"ERROR: end {end} must be after start {start}"
    if s < _to_min(wh["start"]) or e > _to_min(wh["end"]):
        return f"ERROR: {date} {start}-{end} is outside working hours {wh['start']}-{wh['end']}"
    for b0, b1 in _busy_intervals(state["owner"]["events"], date):
        if _overlaps(s, e, b0, b1):
            return f"ERROR: {date} {start}-{end} conflicts with an existing event"
    for name in attendees or []:
        person = state["participants"].get(name)
        if person is None:
            return f"ERROR: unknown participant '{name}'"
        for b0, b1 in _busy_intervals(person["events"], date):
            if _overlaps(s, e, b0, b1):
                return f"ERROR: {name} is busy at {date} {start}-{end}"
    event = {"title": title, "date": date, "start": start, "end": end}
    if attendees:
        event["attendees"] = list(attendees)
    state["owner"]["events"].append(event)
    return f"OK: booked '{title}' on {date} {start}-{end}"


def _find(state: dict, date: str, start: str) -> dict | None:
    return next(
        (e for e in state["owner"]["events"] if e["date"] == date and e["start"] == start),
        None,
    )


def update_event(
    state: dict,
    date: str,
    start: str,
    new_date: str | None = None,
    new_start: str | None = None,
    new_end: str | None = None,
    new_title: str | None = None,
) -> str:
    event = _find(state, date, start)
    if event is None:
        return f"ERROR: no event on {date} at {start}"
    if new_date or new_start or new_end:
        target_date = new_date or event["date"]
        target_start = new_start or event["start"]
        target_end = new_end or event["end"]
        others = [e for e in state["owner"]["events"] if e is not event]
        s, e = _to_min(target_start), _to_min(target_end)
        if s >= e:
            return f"ERROR: end {target_end} must be after start {target_start}"
        for b0, b1 in _busy_intervals(others, target_date):
            if _overlaps(s, e, b0, b1):
                return f"ERROR: {target_date} {target_start}-{target_end} conflicts with an existing event"
        event["date"], event["start"], event["end"] = target_date, target_start, target_end
    if new_title:
        event["title"] = new_title
    return f"OK: updated event -> {event}"


def delete_event(state: dict, date: str, start: str) -> str:
    event = _find(state, date, start)
    if event is None:
        return f"ERROR: no event on {date} at {start}"
    state["owner"]["events"].remove(event)
    return f"OK: deleted event on {date} {start}"


def flaky_error(rate: float, seed: str, counter: int) -> str | None:
    """Deterministic transient-failure decision for a given write index.

    Same (seed, counter) always yields the same verdict, so evaluation runs are
    reproducible while still forcing the agent to retry.
    """
    if rate <= 0:
        return None
    if random.Random(f"{seed}:{counter}").random() < rate:
        return "ERROR: transient failure, please retry"
    return None


def load_fixture(path_text: str) -> dict:
    """Merge a fixture (JSON text) onto the default state so partial fixtures work."""
    import json

    data = json.loads(path_text)
    state = default_state()
    state.update(deepcopy(data))
    state.setdefault("_writes", 0)
    return state
