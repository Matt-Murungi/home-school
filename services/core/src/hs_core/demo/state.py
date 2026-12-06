"""Session state machine for the demo slice (SR §7.4, ported from `appwrite/session_rules.py`).

The production implementation is W01 (#97); this module is the demo's single source of the
allowed edges so the API cannot drift from the M02 reference while the full service is built.
"""

from __future__ import annotations

STATES = (
    "scheduled",
    "checked_in",
    "checked_out",
    "awaiting_confirmation",
    "confirmed",
    "disputed",
    "void",
    "incomplete",
    "cancelled_by_parent_late",
    "cancelled_by_parent_ontime",
    "cancelled_by_teacher",
    "no_show",
)

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "scheduled": frozenset(
        {
            "checked_in",
            "cancelled_by_parent_late",
            "cancelled_by_parent_ontime",
            "cancelled_by_teacher",
            "no_show",
        }
    ),
    "checked_in": frozenset({"checked_out", "incomplete"}),
    "checked_out": frozenset({"awaiting_confirmation"}),
    "awaiting_confirmation": frozenset({"confirmed", "disputed"}),
    "disputed": frozenset({"confirmed", "void"}),
    "incomplete": frozenset({"confirmed", "void"}),
    "confirmed": frozenset(),
    "void": frozenset(),
    "no_show": frozenset(),
    "cancelled_by_parent_late": frozenset(),
    "cancelled_by_parent_ontime": frozenset(),
    "cancelled_by_teacher": frozenset(),
}

SLOT_RELEASED = frozenset(
    {
        "cancelled_by_parent_late",
        "cancelled_by_parent_ontime",
        "cancelled_by_teacher",
        "no_show",
        "void",
    }
)


class InvalidTransition(ValueError):
    pass


def check_transition(old: str, new: str) -> None:
    if old not in ALLOWED_TRANSITIONS or new not in ALLOWED_TRANSITIONS:
        raise InvalidTransition(f"unknown session state in {old!r} -> {new!r}")
    if new not in ALLOWED_TRANSITIONS[old]:
        raise InvalidTransition(f"session transition {old} -> {new} is not allowed (SR 7.4)")
