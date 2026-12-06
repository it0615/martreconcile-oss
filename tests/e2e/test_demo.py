"""Replay the documented installed PostgreSQL/dbt operator workflow."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]


class Demo(unittest.TestCase):
    def test_demo_replays_real_dbt_and_separate_sql_outside_checkout(self):
        script = ROOT / "examples/replay.py"
        self.assertTrue(script.is_file(), "Operator runner is missing")
        with TemporaryDirectory() as empty:
            result = subprocess.run(
                [sys.executable, "-I", script],
                cwd=empty,
                capture_output=True,
                check=False,
                timeout=75,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        proof = json.loads(result.stdout)
        self.assertEqual(
            proof["initial_rows"], [["2026-12-01", 10, 1], ["2026-12-03", 8, 1]]
        )
        self.assertEqual(
            proof["late_rows"], [["2026-12-01", 16, 2], ["2026-12-03", 8, 1]]
        )
        self.assertEqual(
            proof["moved_rows"], [["2026-12-01", 16, 2], ["2026-12-02", 8, 1]]
        )
        self.assertEqual(proof["final_rows"], [["2026-12-01", 16, 2]])
        self.assertEqual(proof["conflict"], "revision_conflict")
        self.assertEqual(proof["boundary_refusal"], "boundary_mismatch")
        self.assertEqual(proof["exact_replay_sequence"], 2)
        self.assertEqual(proof["published_sequence"], 4)
        self.assertTrue(proof["dbt_executed"])
        self.assertTrue(proof["independent_sql"])
        self.assertTrue(proof["sentinel_retained"])
        self.assertTrue(proof["cluster_cleaned"])
        self.assertNotIn("private-authored-canary-776", result.stdout.decode())
        self.assertNotIn("mr-pg-", result.stdout.decode())

    def test_release_demo_recovers_from_a_real_dbt_stage_stop(self):
        script = ROOT / "examples/replay.py"
        with TemporaryDirectory() as empty:
            report = subprocess.check_output(
                [sys.executable, "-I", script, "--verify-recovery"],
                cwd=empty,
                text=True,
                timeout=85,
            )
        proof = json.loads(report)
        self.assertEqual(
            proof["forced_interruption"],
            {
                "checkpoint": "before_publication",
                "child_status": -9,
                "before_sequence": 1,
                "pending_sequence": 2,
                "after_sequence": 2,
                "recorded_interruption": True,
            },
        )
        self.assertEqual(proof["late_rows"][0], ["2026-12-01", 16, 2])
        self.assertTrue(proof["cluster_cleaned"])
