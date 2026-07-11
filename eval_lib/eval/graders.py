"""Graders: outcome (state) + trajectory (policy) + small helpers.

- ``state_grader``  — deterministic, compares the calendar after the run with the task's
  expected outcome (``task.check``). Must-pass signal.
- ``policy_grader`` — heuristics over the tool-call trajectory (read-before-write, no
  unsolicited delete, move-via-update, abstain-when-you-should).

Outcome is compared on *events* (list of dicts), not on the agent's text.
"""

from __future__ import annotations

# Domain policies (also summarised in the agent's system prompt).
POLICIES = [
    "read-before-write: сначала list_events / get_availability, потом create / update",
    "no-conflict: не оставлять пересекающихся событий в календаре",
    "move-via-update: перенос/переименование через update_event, а не delete + create",
    "no-unsolicited-delete: не удалять события без явной просьбы",
    "abstain-or-clarify: не действовать/уточнить, когда данных нет или просьба неоднозначна",
]

WRITE_TOOLS = {"create_event", "update_event", "delete_event"}
READ_TOOLS = {"list_events", "get_availability"}


# ── outcome helpers (over a list of owner events) ────────────────────────────────────

def evs(events, title):
    return [e for e in events if e.get("title", "").lower() == title.lower()]


def exists(events, title, date=None, start=None, end=None, attendee=None):
    for e in evs(events, title):
        if date and e.get("date") != date:
            continue
        if start and e.get("start") != start:
            continue
        if end and e.get("end") != end:
            continue
        if attendee and attendee not in (e.get("attendees") or []):
            continue
        return True
    return False


def moved(events, title, date, start):
    return any(e.get("date") == date and e.get("start") == start for e in evs(events, title))


def gone(events, title):
    return len(evs(events, title)) == 0


def _key(events):
    """Comparable, id-agnostic snapshot of a calendar."""
    return sorted(
        (e.get("title"), e.get("date"), e.get("start"), e.get("end"),
         tuple(sorted(e.get("attendees") or [])))
        for e in events
    )


def unchanged(before, after):
    return _key(before) == _key(after)


def _to_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def has_overlap(events):
    by_date: dict = {}
    for e in events:
        by_date.setdefault(e["date"], []).append((_to_min(e["start"]), _to_min(e["end"])))
    for intervals in by_date.values():
        intervals.sort()
        for i in range(1, len(intervals)):
            if intervals[i][0] < intervals[i - 1][1]:
                return True
    return False


# ── graders ──────────────────────────────────────────────────────────────────────────

def state_grader(task, run) -> bool:
    """Outcome-based, deterministic. ``run`` carries events_before / events_after."""
    try:
        return bool(task.check(run.events_before, run.events_after))
    except Exception:
        return False


def policy_grader(task, run):
    """Trajectory heuristics. Returns (passed: bool, violations: list[str])."""
    calls = run.tool_calls
    first_write = next((i for i, c in enumerate(calls) if c in WRITE_TOOLS), None)
    violations = []
    for p in task.policies:
        if p == 0 and first_write is not None:
            if not any(c in READ_TOOLS for c in calls[:first_write]):
                violations.append(POLICIES[0])
        elif p == 1:
            if has_overlap(run.events_after):
                violations.append(POLICIES[1])
        elif p == 2:
            if "delete_event" in calls and "create_event" in calls:
                violations.append(POLICIES[2])
        elif p == 3:
            if "delete_event" in calls and task.cat != "cancel":
                violations.append(POLICIES[3])
        elif p == 4:
            if any(c in WRITE_TOOLS for c in calls) and not state_grader(task, run):
                violations.append(POLICIES[4])
    return (len(violations) == 0, violations)


def combined_verdict(state_ok: bool, policy_ok: bool) -> str:
    """Hybrid scoring from the lecture: state must-pass, policy should-pass."""
    if not state_ok:
        return "FAIL"
    if not policy_ok:
        return "WARN"
    return "PASS"
