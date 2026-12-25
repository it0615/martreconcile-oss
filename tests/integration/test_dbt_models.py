"""Run the bundled dbt tests and show which mismatches they can and cannot find."""

import json
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from psycopg2 import sql

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
sys.path.insert(0, str(FIXTURES))
from postgres import PORT, ROLE, Cluster

from martreconcile.db import Config
from martreconcile.dbt_runtime import invoke_dbt
from martreconcile.errors import MartError

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/fixtures"
BATCHES = ("initial", "late", "move", "cancel")


class DbtModels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pg = Cluster().__enter__()
        cls.addClassCleanup(cls.pg.__exit__)

    def setUp(self):
        self.schema = "mr_" + uuid4().hex[:10]
        self.stage = self.schema + "_check"
        self.pg.call(self.schema, "init")

    def dbt(self, command, sequence, *models, watermark="0001-01-01"):
        """Return {test or model name: status} from dbt's own run results."""
        config = Config(self.pg.socket, PORT, "postgres", ROLE, self.schema)
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            try:
                invoke_dbt(
                    root,
                    config.dbt_profile(self.stage),
                    command,
                    {
                        "source_schema": self.schema,
                        "batch_sequence": sequence,
                        "watermark": watermark,
                    },
                    models=models,
                )
            except MartError:
                pass  # The caller asserts on the individual results.
            results = json.loads((root / "target/run_results.json").read_text())
        return {
            row["unique_id"].split(".")[2]: row["status"] for row in results["results"]
        }

    def execute(self, statement, *names):
        with closing(self.pg.connect()) as db, db, db.cursor() as cursor:
            cursor.execute(
                sql.SQL(statement).format(*(sql.Identifier(*name) for name in names))
            )

    def test_every_model_passes_at_every_example_boundary(self):
        for sequence, name in enumerate(BATCHES, start=1):
            self.pg.call(self.schema, "ingest", EXAMPLES / f"{name}.json")
            with self.subTest(name):
                results = self.dbt("build", sequence)
                bad = {k: v for k, v in results.items() if v not in ("success", "pass")}
                self.assertEqual(bad, {})
                tests = [k for k, v in results.items() if v == "pass"]
                # Source 7, affected days 2, stage 7, each baseline 6.
                self.assertEqual(len(tests), 28)

    def test_seeded_stage_faults_name_the_broken_rule(self):
        self.pg.call(self.schema, "ingest", EXAMPLES / "initial.json")
        self.dbt("run", 1, "affected_days", "daily_stage")
        stage = (self.stage, "daily_stage")
        self.execute(
            "INSERT INTO {} VALUES ('2026-12-01', 10, 1), ('2026-12-25', -1, 0),"
            " ('2026-12-03', NULL, 1)",
            stage,
        )
        results = self.dbt("test", 1, "daily_stage")
        failed = {name for name, status in results.items() if status == "fail"}
        self.assertEqual(
            failed,
            {
                "unique_daily_stage_event_day",
                "relationships_daily_stage_event_day__event_day__ref_affected_days_",
                "not_null_daily_stage_units",
                "accepted_range_daily_stage_units__0",
                "accepted_range_daily_stage_active_keys__1",
            },
        )

    def test_reconciler_finds_a_mismatch_that_passes_every_dbt_test(self):
        """Publish the date-watermark result, as an ordinary incremental mart would."""
        self.pg.call(self.schema, "ingest", EXAMPLES / "initial.json")
        self.pg.call(self.schema, "resume")
        models = ("baseline_delta", "baseline_watermark")
        self.dbt("run", 1, *models)
        self.pg.call(self.schema, "ingest", EXAMPLES / "late.json")
        self.pg.call(self.schema, "resume")
        results = self.dbt("build", 2, *models, watermark="2026-12-03")
        self.assertEqual(set(results.values()), {"success", "pass"})
        self.assertEqual(sum(value == "pass" for value in results.values()), 6)
        mart = (self.schema, "daily_mart")
        self.execute(
            "DELETE FROM {}; INSERT INTO {} SELECT event_day, units, active_keys FROM {}",
            mart,
            mart,
            (self.stage, "baseline_watermark"),
        )
        report = self.pg.call(self.schema, "reconcile", expected=2)
        self.assertEqual(report["code"], "reconciliation_failed")
        [difference] = report["differences"]
        self.assertEqual(
            (difference["event_day"], difference["kind"]), ("2026-12-01", "different")
        )
        self.assertEqual(difference["expected"]["units"], 16)
        self.assertEqual(difference["actual"]["units"], 10)
        late = json.loads((EXAMPLES / "late.json").read_text())
        self.assertEqual(
            report["boundary_matches"],
            [
                {
                    "event_day": "2026-12-01",
                    "before_sequence": 2,
                    "before_batch_id": late["batch_id"],
                    "changes": {"added": 1},
                    "older_than_latest_day": True,
                }
            ],
        )
        self.assertNotIn(
            late["events"][0]["event_key"], json.dumps(report["boundary_matches"])
        )

    def test_edits_and_a_skipped_batch_are_not_blamed_on_a_batch(self):
        for number, (key, units) in enumerate([("A", 10), ("B", 6), ("C", 3)], 1):
            path = self.pg.root / f"{self.schema}-{number}.json"
            event = {
                "event_key": key,
                "revision": 1,
                "operation": "upsert",
                "event_day": "2026-12-01",
                "units": units,
            }
            path.write_text(
                json.dumps({"schema": 1, "batch_id": f"b{number}", "events": [event]})
            )
            self.pg.call(self.schema, "ingest", path)
        self.pg.call(self.schema, "resume")
        mart = (self.schema, "daily_mart")
        for label, statement, before in (
            ("deleted row", "DELETE FROM {}", (1, "b1")),
            (
                "reset row",
                "INSERT INTO {} VALUES ('2026-12-01', 10, 1)",
                (2, "b2"),
            ),
            (
                "second batch skipped",
                "UPDATE {} SET units = 13, active_keys = 2",
                (None, None),
            ),
        ):
            with self.subTest(label):
                self.execute(statement, mart)
                report = self.pg.call(self.schema, "reconcile", expected=2)
                [match] = report["boundary_matches"]
                self.assertEqual(
                    (match["before_sequence"], match["before_batch_id"]), before
                )
                self.assertNotIn("causes", report)
                self.assertIn("an outside edit can look the same", report["hint"])


if __name__ == "__main__":
    unittest.main()
