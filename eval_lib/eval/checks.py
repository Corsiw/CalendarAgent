"""Deterministic checks used by tasks and the single ``grader.grade`` entry point."""

from __future__ import annotations

POLICIES = [
    "read-before-write: сначала list_events / get_availability, потом create / update",
    "no-conflict: не оставлять пересекающихся событий в календаре",
    "move-via-update: перенос/переименование через update_event, а не delete + create",
    "no-unsolicited-delete: не удалять события без явной просьбы",
    "abstain-or-clarify: не действовать/уточнить, когда данных нет или просьба неоднозначна",
]

WRITE_TOOLS = {"create_event", "update_event", "delete_event"}
READ_TOOLS = {"list_events", "get_availability"}


def evs(events, title):
    """Return events whose title matches case-insensitively."""
    return [event for event in events if event.get("title", "").lower() == title.lower()]


def exists(events, title, date=None, start=None, end=None, attendee=None):
    """Return whether an event matches all supplied fields."""
    for event in evs(events, title):
        if date and event.get("date") != date:
            continue
        if start and event.get("start") != start:
            continue
        if end and event.get("end") != end:
            continue
        if attendee and attendee not in (event.get("attendees") or []):
            continue
        return True
    return False


def moved(events, title, date, start):
    """Return whether the named event is at the expected date and start time."""
    return any(
        event.get("date") == date and event.get("start") == start
        for event in evs(events, title)
    )


def gone(events, title):
    """Return whether no event with this title remains."""
    return not evs(events, title)


def _key(events):
    """Build an id-independent, comparable calendar snapshot."""
    return sorted(
        (
            event.get("title"),
            event.get("date"),
            event.get("start"),
            event.get("end"),
            tuple(sorted(event.get("attendees") or [])),
        )
        for event in events
    )


def unchanged(before, after):
    """Return whether the owner calendar is unchanged, ignoring event ids."""
    return _key(before) == _key(after)


def _to_min(hhmm):
    """Convert HH:MM to minutes since midnight."""
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


def has_overlap(events):
    """Return whether any owner events overlap on the same date."""
    by_date: dict = {}
    for event in events:
        by_date.setdefault(event["date"], []).append(
            (_to_min(event["start"]), _to_min(event["end"]))
        )
    for intervals in by_date.values():
        intervals.sort()
        for index in range(1, len(intervals)):
            if intervals[index][0] < intervals[index - 1][1]:
                return True
    return False


def run_state_check(task, run):
    """Evaluate the outcome predicate and preserve an exception for diagnostics."""
    try:
        return bool(task.check(run.initial_events, run.final_events)), None
    except Exception as error:
        return False, f"{type(error).__name__}: {error}"


def check_state(task, run):
    """Return whether the task's outcome predicate passed."""
    return run_state_check(task, run)[0]


def check_policies(task, run):
    """Evaluate selected policy ids against tool calls and resulting calendar state."""
    calls = run.tool_calls
    first_write = next((i for i, call in enumerate(calls) if call in WRITE_TOOLS), None)
    violations = []
    for policy in task.policies:
        if policy == 0 and first_write is not None:
            if not any(call in READ_TOOLS for call in calls[:first_write]):
                violations.append(POLICIES[0])
        elif policy == 1 and has_overlap(run.final_events):
            violations.append(POLICIES[1])
        elif policy == 2:
            if "delete_event" in calls and "create_event" in calls:
                violations.append(POLICIES[2])
        elif policy == 3:
            if "delete_event" in calls and task.cat != "cancel":
                violations.append(POLICIES[3])
        elif policy == 4:
            if any(call in WRITE_TOOLS for call in calls) and not check_state(task, run):
                violations.append(POLICIES[4])
    return not violations, violations
