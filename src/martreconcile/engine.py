"""Parse exact event revisions independently of database and dbt execution."""

import hashlib
import json
import os
import re
import stat
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from .errors import MartError

MAX_BATCH_BYTES = 4 * 1024 * 1024
MAX_EVENTS = 10_000
MAX_REVISION = 2_147_483_647
MAX_UNITS = 1_000_000_000
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")
ISO_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


@dataclass(frozen=True)
class Event:
    key: str
    revision: int
    operation: Literal["upsert", "delete"]
    day: date | None
    units: int | None

    def payload(self) -> dict[str, object]:
        value: dict[str, object] = {
            "event_key": self.key,
            "revision": self.revision,
            "operation": self.operation,
        }
        if self.day is not None:
            value.update(event_day=self.day.isoformat(), units=self.units)
        return value


@dataclass(frozen=True)
class Batch:
    batch_id: str
    fingerprint: str
    events: tuple[Event, ...]


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise MartError("invalid_input")
        result[key] = value
    return result


def _identifier(raw: object) -> str:
    if not isinstance(raw, str) or not IDENTIFIER.fullmatch(raw):
        raise MartError("invalid_input")
    return raw


def _integer(raw: object, minimum: int, maximum: int) -> int:
    if type(raw) is not int or not minimum <= raw <= maximum:
        raise MartError("invalid_input")
    return raw


def _event(value: object) -> Event:
    if not isinstance(value, dict):
        raise MartError("invalid_input")
    key = _identifier(value.get("event_key"))
    revision = _integer(value.get("revision"), 1, MAX_REVISION)
    required = {"event_key", "revision", "operation"}
    operation = value.get("operation")
    if operation == "delete" and value.keys() == required:
        return Event(key, revision, "delete", None, None)
    if operation != "upsert" or value.keys() != required | {"event_day", "units"}:
        raise MartError("invalid_input")
    day = value["event_day"]
    if not isinstance(day, str) or not ISO_DAY.fullmatch(day):
        raise MartError("invalid_input")
    try:
        parsed_day = date.fromisoformat(day)
    except ValueError:
        raise MartError("invalid_input") from None
    return Event(
        key, revision, "upsert", parsed_day, _integer(value["units"], 0, MAX_UNITS)
    )


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def normalize(body: bytes) -> Batch:
    if len(body) > MAX_BATCH_BYTES:
        raise MartError("invalid_input")
    try:
        root = json.loads(body.decode("utf-8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise MartError("invalid_input") from None
    if not isinstance(root, dict) or root.keys() != {"schema", "batch_id", "events"}:
        raise MartError("invalid_input")
    _integer(root["schema"], 1, 1)
    identifier = _identifier(root["batch_id"])
    events = root["events"]
    if not isinstance(events, list) or not 1 <= len(events) <= MAX_EVENTS:
        raise MartError("invalid_input")
    parsed = [_event(row) for row in events]
    parsed.sort(key=lambda row: (row.key, row.revision, _canonical(row.payload())))
    encoded = _canonical(
        {
            "schema": 1,
            "batch_id": identifier,
            "events": [event.payload() for event in parsed],
        }
    ).encode("utf-8")
    return Batch(identifier, hashlib.sha256(encoded).hexdigest(), tuple(parsed))


def read_batch(path: Path) -> Batch:
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BATCH_BYTES:
                raise MartError("invalid_input")
            return normalize(source.read(MAX_BATCH_BYTES + 1))
    except (OSError, ValueError):
        raise MartError("invalid_input") from None


def new_revisions(events: Iterable[Event], known: Iterable[Event]) -> tuple[Event, ...]:
    """Validate a whole prepared batch; return only unseen revisions."""
    held = {(event.key, event.revision): event for event in known}
    additions = []
    for candidate in events:
        identity = candidate.key, candidate.revision
        existing = held.get(identity)
        if existing is None:
            held[identity] = candidate
            additions.append(candidate)
        elif existing != candidate:
            raise MartError("revision_conflict")
    return tuple(additions)
