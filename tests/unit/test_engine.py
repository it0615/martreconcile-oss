"""Fixed and seeded evidence for strict input and independent reconciliation."""

import hashlib
import itertools
import json
import random
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from martreconcile.errors import MartError

D1 = "2026-12-01"
D2 = "2026-12-02"
D3 = "2026-12-03"


def record(key, revision, day=None, units=None):
    row = {
        "event_key": key,
        "revision": revision,
        "operation": "delete" if day is None else "upsert",
    }
    if day is not None:
        row.update(event_day=day, units=units)
    return row


def batch(*rows, batch_id="run-1"):
    return json.dumps({"schema": 1, "batch_id": batch_id, "events": rows}).encode()


class CoreTests(unittest.TestCase):
    def test_stable_canonical_fingerprint_and_multiplicity(self):
        from martreconcile.engine import normalize

        first = record("x", 1, D1, 10)
        second = record("a", 1, D2, 0)
        left = normalize(batch(first, second))
        right = normalize(batch(second, first))
        expected = hashlib.sha256(
            b'{"batch_id":"run-1","events":[{"event_day":"2026-12-02","event_key":"a",'
            b'"operation":"upsert","revision":1,"units":0},{"event_day":"2026-12-01",'
            b'"event_key":"x","operation":"upsert","revision":1,"units":10}],"schema":1}'
        ).hexdigest()
        self.assertEqual(left, right)
        self.assertEqual(left.fingerprint, expected)
        self.assertNotEqual(
            normalize(batch(second, first, first)).fingerprint, expected
        )

    def test_input_bounds_and_untrusted_input_fail_cleanly(self):
        from martreconcile.engine import MAX_BATCH_BYTES, normalize, read_batch

        normal = record("key", 1, D1, 10)
        for raw in (
            b'{"schema":1,"schema":1,"batch_id":"bad","events":[]}',
            b'{"schema":true,"batch_id":"bad","events":[]}',
            batch({**normal, "units": True}),
            batch({**normal, "units": 1.5}),
            batch({**normal, "units": -1}),
            batch({**normal, "units": 1_000_000_001}),
            batch({**normal, "revision": 0}),
            batch({**normal, "event_day": "2026-02-30"}),
            batch({**normal, "event_day": "20261201"}),
            batch({**normal, "event_key": "../private"}),
            batch({**record("key", 1), "units": 0}),
            batch(*([normal] * 10_001)),
            b"\xff",
        ):
            with self.subTest(fingerprint=hashlib.sha256(raw).hexdigest()):
                with self.assertRaises(MartError) as error:
                    normalize(raw)
                self.assertEqual(error.exception.code, "invalid_input")
        with TemporaryDirectory() as working:
            root = Path(working)
            source = root / "input.json"
            document = batch(normal)
            source.write_bytes(document.ljust(MAX_BATCH_BYTES))
            self.assertEqual(read_batch(source), normalize(document))
            source.write_bytes(document.ljust(MAX_BATCH_BYTES + 1))
            with self.assertRaises(MartError):
                read_batch(source)
            link = root / "linked"
            link.symlink_to(source)
            with self.assertRaises(MartError):
                read_batch(link)

    def test_duplicates_and_conflicts_cover_past_and_intra_batch_revisions(self):
        from martreconcile.engine import new_revisions, normalize

        original, moved = record("x", 1, D1, 10), record("x", 3, D3, 8)
        earlier = normalize(batch(original, moved)).events
        compatible = normalize(batch(original, record("x", 2, D2, 3), original))
        [added] = new_revisions(compatible.events, earlier)
        self.assertEqual(added.revision, 2)
        for conflict in (
            (record("x", 1, D1, 11), record("another", 1, D1, 10)),
            (record("fresh", 1, D1, 8), record("fresh", 1, D2, 8)),
        ):
            with self.subTest(key=conflict[0]["event_key"]):
                with self.assertRaises(MartError) as error:
                    new_revisions(normalize(batch(*conflict)).events, earlier)
                self.assertEqual(error.exception.code, "revision_conflict")
        self.assertEqual(len(earlier), 2)

    def test_independent_reference_handles_move_delete_late_and_zero(self):
        from martreconcile.engine import normalize
        from martreconcile.oracle import Daily, rebuild

        rows = [
            record("x", 1, D1, 10),
            record("x", 3, D3, 8),
            record("x", 2, D1, 12),
            record("x", 4),
            record("x", 5, D1, 0),
        ]
        expected = [
            (Daily(date.fromisoformat(D1), 10, 1),),
            (Daily(date.fromisoformat(D3), 8, 1),),
            (Daily(date.fromisoformat(D3), 8, 1),),
            (),
            (Daily(date.fromisoformat(D1), 0, 1),),
        ]
        for count, intended in enumerate(expected, start=1):
            with self.subTest(count=count):
                self.assertEqual(
                    rebuild(normalize(batch(*rows[:count])).events), intended
                )
        for permutation in itertools.permutations(normalize(batch(*rows)).events):
            self.assertEqual(rebuild(permutation), expected[-1])

    def test_independent_reference_exactly_sums_seeded_integer_inputs(self):
        from martreconcile.engine import normalize
        from martreconcile.oracle import Daily, rebuild

        generator = random.Random(46168)
        units = [generator.randrange(1, 1_000_000_001) for _ in range(50)]
        history = normalize(
            batch(*(record(f"key-{i}", 1, D2, count) for i, count in enumerate(units)))
        ).events
        self.assertEqual(
            rebuild(iter(reversed(history))),
            (Daily(date.fromisoformat(D2), sum(units), len(units)),),
        )

    def test_comparison_exposes_equal_totals_with_displaced_days(self):
        from martreconcile.oracle import Daily, compare

        first, second, third = map(date.fromisoformat, (D1, D2, D3))
        expected = (Daily(first, 10, 1), Daily(second, 8, 1))
        actual = (Daily(first, 10, 2), Daily(third, 8, 1))
        differences = compare(expected, actual)
        self.assertEqual(
            [item.kind for item in differences], ["different", "missing", "extra"]
        )
        self.assertEqual(differences[0].actual.active_keys, 2)
        self.assertEqual(compare(expected, expected), ())
