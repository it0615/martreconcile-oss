"""Compute independent full daily truth from immutable accepted revisions."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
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
