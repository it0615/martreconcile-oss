"""Match a wrong day to the last batch boundary where its value was true."""

import unittest
from datetime import date

from martreconcile.engine import Event
from martreconcile.oracle import Daily, compare, match_boundaries, rebuild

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


class BoundaryMatches(unittest.TestCase):
    def matches(self, through, *actual):
        ledger = [row for row in LEDGER if row[0] <= through]
        differences = compare(rebuild(event for _, event in ledger), actual)
        return [match.public() for match in match_boundaries(ledger, differences)]

    def test_unapplied_late_arrival_matches_the_boundary_before_it(self):
        self.assertEqual(
            self.matches(2, Daily(D1, 10, 1), Daily(D3, 8, 1)),
            [
                {
                    "event_day": "2026-12-01",
                    "before_sequence": 2,
                    "changes": {"added": 1},
                    "older_than_latest_day": True,
                }
            ],
        )

    def test_unapplied_move_explains_both_days(self):
        matches = self.matches(3, Daily(D1, 16, 2), Daily(D3, 8, 1))
        self.assertEqual(
            [(c["event_day"], c["before_sequence"], c["changes"]) for c in matches],
            [
                ("2026-12-02", 3, {"moved_in": 1}),
                ("2026-12-03", 3, {"moved_out": 1}),
            ],
        )

    def test_unapplied_cancellation_explains_a_stale_day(self):
        [match] = self.matches(4, Daily(D1, 16, 2), Daily(D2, 8, 1))
        self.assertEqual(
            (match["before_sequence"], match["changes"]), (4, {"cancelled": 1})
        )

    def test_same_day_correction_and_ignored_lower_revision(self):
        ledger = [
            (1, upsert("A", 1, D1, 10)),
            (2, upsert("A", 3, D1, 12)),
            (3, upsert("A", 2, D2, 99)),
        ]
        differences = compare([Daily(D1, 12, 1)], [Daily(D1, 10, 1)])
        [match] = match_boundaries(ledger, differences)
        self.assertEqual((match.before_sequence, match.changes), (2, {"corrected": 1}))

    def test_first_of_several_unapplied_batches_is_reported(self):
        ledger = [(n, upsert(f"K{n}", 1, D1, n)) for n in (1, 2, 3)]
        differences = compare([Daily(D1, 6, 3)], [Daily(D1, 1, 1)])
        [match] = match_boundaries(ledger, differences)
        self.assertEqual(match.before_sequence, 2)

    def test_value_that_was_never_true_matches_no_boundary(self):
        [match] = self.matches(1, Daily(D1, 999, 1), Daily(D3, 8, 1))
        self.assertEqual(
            match, {"event_day": "2026-12-01", "before_sequence": None, "changes": {}}
        )

    def test_outside_edits_look_like_unapplied_batches(self):
        """Every batch was applied, so a match must not claim otherwise."""
        final = Daily(D1, 16, 2)
        self.assertEqual(self.matches(4, final), [])
        for label, actual, before in (
            ("deleted row", (), 1),
            ("row reset to an older true value", (Daily(D1, 10, 1),), 2),
        ):
            with self.subTest(label):
                [match] = self.matches(4, *actual)
                self.assertEqual(match["before_sequence"], before)

    def test_skipped_middle_batch_matches_no_boundary(self):
        ledger = [(n, upsert(f"K{n}", 1, D1, n)) for n in (1, 2, 3)]
        without_second = Daily(D1, 4, 2)
        [match] = match_boundaries(ledger, compare([Daily(D1, 6, 3)], [without_second]))
        self.assertIsNone(match.before_sequence)


if __name__ == "__main__":
    unittest.main()
