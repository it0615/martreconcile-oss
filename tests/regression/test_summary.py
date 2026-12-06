"""Recalculate timing and mismatch denominators without dropping failures."""

import unittest


class Summary(unittest.TestCase):
    def test_result_groups_report_failures_rate_and_controls_separately(self):
        from benchmarks.summarize import summarize

        data = {
            "timed": [
                {
                    "route": "candidate",
                    "workload": "dense",
                    "elapsed_ms": elapsed,
                    "matched": matched,
                    "status": status,
                }
                for elapsed, matched, status in (
                    (10.0, True, "completed"),
                    (20.0, False, "completed"),
                    (30.0, False, "error"),
                )
            ],
            "semantic": [
                {
                    "route": "watermark",
                    "status": "completed",
                    "matched": False,
                    "difference_counts": {"different": 1},
                },
                {"route": "watermark", "status": "revision_conflict", "matched": True},
            ],
            "controls": [
                {
                    "expected_kind": "missing",
                    "observed_kind": "missing",
                    "matched": True,
                }
            ],
        }
        result = summarize(data)
        [timed] = result["timed"]
        self.assertEqual(timed["attempts"], 3)
        self.assertEqual(timed["completed"], 2)
        self.assertEqual(timed["matched"], 1)
        self.assertEqual(timed["p50_ms"], 15)
        self.assertEqual(timed["p95_ms"], 20)
        self.assertAlmostEqual(timed["batches_per_second"], 2 / 0.06)
        self.assertEqual(result["semantic"]["watermark"]["accepted"], 1)
        self.assertEqual(result["semantic"]["watermark"]["rejected"], 1)
        self.assertEqual(result["semantic"]["watermark"]["different"], 1)
        self.assertEqual(result["controls_passed"], 1)

    def test_committed_local_evidence_verifies_the_route_contrast(self):
        import json
        from pathlib import Path

        from benchmarks.summarize import summarize

        root = Path(__file__).resolve().parents[2]
        data = json.loads((root / "benchmarks/results/local-postgres.json").read_text())
        result = summarize(data)
        self.assertEqual(len(data["semantic"]), 27)
        self.assertEqual(len(data["timed"]), 21)
        self.assertEqual(result["semantic"]["candidate"]["matched"], 7)
        self.assertEqual(result["semantic"]["full"]["matched"], 7)
        self.assertEqual(result["semantic"]["watermark"]["matched"], 1)
        self.assertEqual(result["controls_passed"], 3)
        self.assertTrue(data["owned_cluster_cleaned"])
