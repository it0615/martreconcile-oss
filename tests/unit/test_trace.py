"""Trace a wrong day to the accepted batch the mart failed to apply."""

import unittest
from datetime import date

from martreconcile.engine import Event
from martreconcile.oracle import Daily, compare, rebuild, trace

D1, D2, D3 = date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)


def upsert(key, revision, day, units):
    return Event(key, revision, "upsert", day, units)


LEDGER = (
    (1, upsert("A", 1, D1, 10)),
    (1, upsert("B", 1, D3, 8)),
    (2, upsert("C", 1, D1, 6)),
    (3, upsert("B", 2, D2, 8)),
    (4, Event("B", 3, "delete", None, None)),
)


class Trace(unittest.TestCase):
    def causes(self, through, *actual):
        ledger = [row for row in LEDGER if row[0] <= through]
        differences = compare(rebuild(event for _, event in ledger), actual)
        return [cause.public() for cause in trace(ledger, differences)]

    def test_late_arrival_is_named_as_the_missing_batch(self):
        self.assertEqual(
            self.causes(2, Daily(D1, 10, 1), Daily(D3, 8, 1)),
            [
                {
                    "event_day": "2026-12-01",
                    "sequence": 2,
                    "changes": {"added": 1},
                    "older_than_latest_day": True,
                }
            ],
        )

    def test_unapplied_move_explains_both_days(self):
        causes = self.causes(3, Daily(D1, 16, 2), Daily(D3, 8, 1))
        self.assertEqual(
            [(c["event_day"], c["sequence"], c["changes"]) for c in causes],
            [
                ("2026-12-02", 3, {"moved_in": 1}),
                ("2026-12-03", 3, {"moved_out": 1}),
            ],
        )

    def test_unapplied_cancellation_explains_a_stale_day(self):
        [cause] = self.causes(4, Daily(D1, 16, 2), Daily(D2, 8, 1))
        self.assertEqual((cause["sequence"], cause["changes"]), (4, {"cancelled": 1}))

    def test_same_day_correction_and_ignored_lower_revision(self):
        ledger = [
            (1, upsert("A", 1, D1, 10)),
            (2, upsert("A", 3, D1, 12)),
            (3, upsert("A", 2, D2, 99)),
        ]
        differences = compare([Daily(D1, 12, 1)], [Daily(D1, 10, 1)])
        [cause] = trace(ledger, differences)
        self.assertEqual((cause.sequence, cause.changes), (2, {"corrected": 1}))

    def test_first_of_several_unapplied_batches_is_the_cause(self):
        ledger = [(n, upsert(f"K{n}", 1, D1, n)) for n in (1, 2, 3)]
        differences = compare([Daily(D1, 6, 3)], [Daily(D1, 1, 1)])
        [cause] = trace(ledger, differences)
        self.assertEqual(cause.sequence, 2)

    def test_value_that_was_never_true_has_no_invented_cause(self):
        [cause] = self.causes(1, Daily(D1, 999, 1), Daily(D3, 8, 1))
        self.assertEqual(
            cause, {"event_day": "2026-12-01", "sequence": None, "changes": {}}
        )


if __name__ == "__main__":
    unittest.main()
