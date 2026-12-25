"""Compute independent full daily truth from immutable accepted revisions."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from itertools import groupby
from typing import Literal

from .engine import Event


@dataclass(frozen=True)
class Daily:
    day: date
    units: int
    active_keys: int

    def public(self) -> dict[str, str | int]:
        return {
            "event_day": self.day.isoformat(),
            "units": self.units,
            "active_keys": self.active_keys,
        }


@dataclass(frozen=True)
class Difference:
    day: date
    kind: Literal["missing", "extra", "different"]
    expected: Daily | None
    actual: Daily | None

    def public(self) -> dict[str, object]:
        return {
            "event_day": self.day.isoformat(),
            "kind": self.kind,
            "expected": self.expected.public() if self.expected else None,
            "actual": self.actual.public() if self.actual else None,
        }


def rebuild(history: Iterable[Event]) -> tuple[Daily, ...]:
    latest: dict[str, Event] = {}
    for event in history:
        previous = latest.get(event.key)
        if previous is None or previous.revision < event.revision:
            latest[event.key] = event
    totals: dict[date, tuple[int, int]] = {}
    for event in latest.values():
        if event.day is not None and event.units is not None:
            units, active = totals.get(event.day, (0, 0))
            totals[event.day] = units + event.units, active + 1
    return tuple(Daily(day, *totals[day]) for day in sorted(totals))


def compare(
    expected: Iterable[Daily], actual: Iterable[Daily]
) -> tuple[Difference, ...]:
    reference = {row.day: row for row in expected}
    observed = {row.day: row for row in actual}
    differences = []
    for day in sorted(reference.keys() | observed.keys()):
        wanted, obtained = reference.get(day), observed.get(day)
        if wanted is None:
            differences.append(Difference(day, "extra", None, obtained))
        elif obtained is None:
            differences.append(Difference(day, "missing", wanted, None))
        elif wanted != obtained:
            differences.append(Difference(day, "different", wanted, obtained))
    return tuple(differences)


@dataclass(frozen=True)
class Cause:
    """The first batch whose effect on one wrong day is absent from the mart."""

    day: date
    sequence: int | None = None
    changes: dict[str, int] = field(default_factory=dict)
    older_than_latest_day: bool = False

    def public(self) -> dict[str, object]:
        value: dict[str, object] = {
            "event_day": self.day.isoformat(),
            "sequence": self.sequence,
            "changes": self.changes,
        }
        if self.sequence is not None:
            value["older_than_latest_day"] = self.older_than_latest_day
        return value


def _changes(before: Event | None, after: Event) -> Iterable[tuple[date, str]]:
    source = before.day if before else None
    if source == after.day:
        if source is not None and before and before.units != after.units:
            yield source, "corrected"
        return
    if source is not None:
        yield source, "moved_out" if after.day else "cancelled"
    if after.day is not None:
        yield after.day, "moved_in" if source else "added"


def trace(
    history: Iterable[tuple[int, Event]], differences: Iterable[Difference]
) -> tuple[Cause, ...]:
    """Find the last boundary at which each wrong day was still right.

    The batch after that boundary is the cause. A day whose value was never
    true at any boundary keeps an empty cause: the ledger cannot explain it.
    """
    wrong = {row.day: row.actual for row in differences}
    causes = {day: Cause(day) for day in wrong}
    # Before the first batch the true mart is empty.
    agreed = {day: actual is None for day, actual in wrong.items()}
    latest: dict[str, Event] = {}
    totals: dict[date, tuple[int, int]] = {}
    ordered = sorted(history, key=lambda row: row[0])
    for sequence, rows in groupby(ordered, key=lambda row: row[0]):
        newest = max(totals, default=date.min)
        updates: dict[str, Event] = {}
        for _, event in rows:
            held = updates.get(event.key) or latest.get(event.key)
            if held is None or held.revision < event.revision:
                updates[event.key] = event
        changed: dict[date, Counter[str]] = {}
        for key, event in updates.items():
            before = latest.get(key)
            for day, kind in _changes(before, event):
                changed.setdefault(day, Counter())[kind] += 1
            for state, sign in ((before, -1), (event, 1)):
                if state and state.day is not None and state.units is not None:
                    units, active = totals.get(state.day, (0, 0))
                    totals[state.day] = units + sign * state.units, active + sign
                    if not totals[state.day][1]:
                        del totals[state.day]
            latest[key] = event
        for day in changed.keys() & wrong.keys():
            truth = Daily(day, *totals[day]) if day in totals else None
            if truth == wrong[day]:
                agreed[day], causes[day] = True, Cause(day)
            elif agreed[day]:
                agreed[day] = False
                causes[day] = Cause(
                    day, sequence, dict(sorted(changed[day].items())), day < newest
                )
    return tuple(causes[day] for day in sorted(causes))
