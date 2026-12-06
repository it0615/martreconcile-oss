"""Verify actual published PostgreSQL rows and dbt fault boundaries."""

import json
import select
import signal
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from psycopg2 import sql

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
sys.path.insert(0, str(FIXTURES))
from postgres import PORT, ROLE, Cluster

D1, D2, D3 = "2026-12-01", "2026-12-02", "2026-12-03"


def event(key, version, day=None, units=None):
    value = {
        "event_key": key,
        "revision": version,
        "operation": "upsert" if day else "delete",
    }
    if day:
        value.update(event_day=day, units=units)
    return value


class LocalPostgres(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pg = Cluster().__enter__()
        cls.addClassCleanup(cls.pg.__exit__)

    def setUp(self):
        self.schema = "mr_" + uuid4().hex[:10]
        self.pg.call(self.schema, "init")

    def batch(self, label, *events):
        path = self.pg.root / f"{self.schema}-{uuid4().hex[:8]}.json"
        path.write_text(json.dumps({"schema": 1, "batch_id": label, "events": events}))
        return path

    def apply(self, path):
        accepted = self.pg.call(self.schema, "ingest", path)
        final = self.pg.call(self.schema, "resume")
        self.assertEqual(accepted["sequence"], final["published_sequence"])
        checked = self.pg.call(self.schema, "reconcile")
        self.assertEqual(checked["differences"], [])
        return final

    def rows(self):
        with closing(self.pg.connect()) as db, db.cursor() as cursor:
            cursor.execute(
                sql.SQL(
                    "SELECT event_day::text, units::bigint, active_keys FROM {} "
                    "ORDER BY event_day"
                ).format(sql.Identifier(self.schema, "daily_mart"))
            )
            return cursor.fetchall()

    def test_actual_dbt_candidates_handle_late_move_and_last_delete(self):
        first = self.batch("first", event("A", 1, D1, 10), event("B", 1, D3, 8))
        self.apply(first)
        self.assertEqual(self.rows(), [(D1, 10, 1), (D3, 8, 1)])
        accepted = self.pg.call(
            self.schema, "ingest", self.batch("late", event("C", 1, D1, 6))
        )
        self.assertEqual(accepted["sequence"], 2)
        self.assertEqual(self.rows(), [(D1, 10, 1), (D3, 8, 1)])
        processing = self.pg.call(self.schema, "resume")
        self.assertEqual(
            processing["applied"][0]["models"],
            ["model.martreconcile.affected_days", "model.martreconcile.daily_stage"],
        )
        self.assertEqual(self.rows(), [(D1, 16, 2), (D3, 8, 1)])
        self.apply(self.batch("move", event("B", 3, D2, 0), event("B", 2, D3, 7)))
        self.assertEqual(self.rows(), [(D1, 16, 2), (D2, 0, 1)])
        self.apply(self.batch("delete", event("B", 4)))
        self.assertEqual(self.rows(), [(D1, 16, 2)])
        self.assertEqual(self.pg.call(self.schema, "mart")["published_sequence"], 4)

    def test_concurrent_replay_and_conflict_preserve_prior_rows(self):
        source = self.batch("first", event("X", 1, D1, 10))
        with ThreadPoolExecutor(max_workers=2) as pool:
            commands = [
                pool.submit(
                    subprocess.run,
                    self.pg.cli(self.schema, "ingest", source),
                    capture_output=True,
                    check=False,
                    timeout=25,
                )
                for _ in range(2)
            ]
            results = [call.result(timeout=30) for call in commands]
        self.assertIn(0, [item.returncode for item in results])
        replay = self.pg.call(self.schema, "ingest", source)
        self.assertEqual(replay["sequence"], 1)
        self.assertEqual(replay["status"], "replay")
        self.assertEqual(
            self.pg.call(
                self.schema,
                "ingest",
                self.batch("first", event("X", 1, D1, 11)),
                expected=2,
            )["code"],
            "batch_conflict",
        )
        self.assertEqual(
            self.pg.call(
                self.schema,
                "ingest",
                self.batch("mixed", event("second", 1, D2, 1), event("X", 1, D1, 11)),
                expected=2,
            )["code"],
            "revision_conflict",
        )
        self.pg.call(self.schema, "resume")
        self.assertEqual(self.rows(), [(D1, 10, 1)])
        self.assertEqual(self.pg.call(self.schema, "status")["accepted_sequence"], 1)

    def test_different_batch_race_converges_and_preserves_unrelated_schema(self):
        first = self.batch("one", event("same", 3, D1, 5))
        second = self.batch("two", event("same", 2, D2, 8))
        sentinel = "spare_" + uuid4().hex[:10]
        with closing(self.pg.connect()) as db, db, db.cursor() as cursor:
            cursor.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(sentinel)))
            cursor.execute(
                sql.SQL("CREATE TABLE {} (value integer)").format(
                    sql.Identifier(sentinel, "retained")
                )
            )
            cursor.execute(
                sql.SQL("INSERT INTO {} VALUES (123)").format(
                    sql.Identifier(sentinel, "retained")
                )
            )
        with ThreadPoolExecutor(max_workers=2) as pool:
            calls = [
                pool.submit(
                    subprocess.run,
                    self.pg.cli(self.schema, "ingest", path),
                    capture_output=True,
                    check=False,
                    timeout=20,
                )
                for path in (first, second)
            ]
            for call in calls:
                result = call.result(timeout=25)
                if result.returncode != 0:
                    self.assertEqual(json.loads(result.stderr)["code"], "busy")
        identities = [
            self.pg.call(self.schema, "ingest", path)["sequence"]
            for path in (first, second)
        ]
        self.assertCountEqual(identities, [1, 2])
        self.assertEqual(self.pg.call(self.schema, "resume")["published_sequence"], 2)
        self.assertEqual(self.rows(), [(D1, 5, 1)])
        with closing(self.pg.connect()) as db, db.cursor() as cursor:
            cursor.execute(
                sql.SQL("SELECT value FROM {}").format(
                    sql.Identifier(sentinel, "retained")
                )
            )
            self.assertEqual(cursor.fetchall(), [(123,)])

    def test_dbt_failure_leaves_published_boundary_then_resumes(self):
        self.apply(self.batch("initial", event("X", 1, D1, 10)))
        self.pg.call(self.schema, "ingest", self.batch("late", event("Y", 1, D1, 6)))
        table = sql.Identifier(self.schema, "accepted_history")
        with closing(self.pg.connect()) as db, db, db.cursor() as cursor:
            cursor.execute(
                sql.SQL("ALTER TABLE {} RENAME COLUMN units TO hidden_units").format(
                    table
                )
            )
        error = self.pg.call(self.schema, "resume", expected=2)
        self.assertEqual(error["code"], "dbt_failed")
        self.assertEqual(self.rows(), [(D1, 10, 1)])
        self.assertEqual(self.pg.call(self.schema, "status")["published_sequence"], 1)
        with closing(self.pg.connect()) as db, db, db.cursor() as cursor:
            cursor.execute(
                sql.SQL("ALTER TABLE {} RENAME COLUMN hidden_units TO units").format(
                    table
                )
            )
        self.pg.call(self.schema, "resume")
        self.assertEqual(self.rows(), [(D1, 16, 2)])

    def test_real_process_interruptions_repair_three_boundaries(self):
        for index, boundary in enumerate(
            ("after_acceptance", "before_publication", "after_publication"), start=1
        ):
            with self.subTest(boundary=boundary):
                source = self.batch(
                    f"boundary-{index}", event(f"key-{index}", 1, D1, index)
                )
                if boundary != "after_acceptance":
                    self.pg.call(self.schema, "ingest", source)
                fixture = FIXTURES / "stop_at_boundary.py"
                with subprocess.Popen(
                    [
                        sys.executable,
                        "-I",
                        fixture,
                        self.pg.socket,
                        str(PORT),
                        ROLE,
                        self.schema,
                        boundary,
                        source,
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    cwd=self.pg.root,
                ) as child:
                    try:
                        self.assertTrue(
                            select.select([child.stdout], [], [], 40)[0], boundary
                        )
                        self.assertEqual(child.stdout.readline().strip(), boundary)
                        before = self.pg.call(self.schema, "status")
                        self.assertEqual(before["accepted_sequence"], index)
                        self.assertEqual(
                            before["published_sequence"],
                            index if boundary == "after_publication" else index - 1,
                        )
                        child.kill()
                        self.assertEqual(child.wait(timeout=8), -signal.SIGKILL)
                    finally:
                        if child.poll() is None:
                            child.kill()
                            child.wait(timeout=8)
                checked = self.pg.call(self.schema, "resume")
                self.assertEqual(checked["published_sequence"], index)
                self.assertEqual(
                    self.pg.call(self.schema, "reconcile")["differences"], []
                )
                self.assertEqual(self.rows(), [(D1, sum(range(1, index + 1)), index)])

    def test_legacy_attempt_without_ownership_proof_preserves_schema(self):
        accepted = self.pg.call(
            self.schema, "ingest", self.batch("pending", event("A", 1, D1, 5))
        )
        stage = self.schema + "_w_deadbeef0001"
        attempts = sql.Identifier(self.schema, "run_attempts")
        sentinel = sql.Identifier(stage, "unrelated")
        with closing(self.pg.connect()) as db, db, db.cursor() as cursor:
            cursor.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(stage)))
            cursor.execute(sql.SQL("CREATE TABLE {} (value int)").format(sentinel))
            cursor.execute(sql.SQL("INSERT INTO {} VALUES (816)").format(sentinel))
            cursor.execute(
                sql.SQL(
                    "INSERT INTO {} (stage_schema,sequence,state) "
                    "VALUES (%s,%s,'staged')"
                ).format(attempts),
                (stage, accepted["sequence"]),
            )
        self.assertEqual(
            self.pg.call(self.schema, "resume", expected=2)["code"], "invalid_state"
        )
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.pg.call(self.schema, "status")["published_sequence"], 0)
        with closing(self.pg.connect()) as db, db, db.cursor() as cursor:
            cursor.execute(sql.SQL("SELECT value FROM {}").format(sentinel))
            self.assertEqual(cursor.fetchall(), [(816,)])
            cursor.execute(
                sql.SQL(
                    "UPDATE {} SET state = 'interrupted' WHERE stage_schema = %s"
                ).format(attempts),
                (stage,),
            )
        self.assertEqual(self.pg.call(self.schema, "resume")["published_sequence"], 1)
        self.assertEqual(self.rows(), [(D1, 5, 1)])

    def test_bounded_audit_correlates_actual_block_and_publication_without_payload(
        self,
    ):
        canary = "unpublished-private-event-marker-472"
        first = self.batch("one", event(canary, 1, D1, 7))
        self.pg.call(self.schema, "ingest", first)
        lock = f"martreconcile:postgres:{self.schema}"
        with closing(self.pg.connect()) as db, db, db.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(hashtextextended(%s, 0))", (lock,))
            self.assertEqual(
                self.pg.call(self.schema, "resume", expected=2)["code"], "busy"
            )
            during = self.pg.call(self.schema, "audit", "--limit", "1")
            self.assertEqual(during["published_sequence"], 0)
            self.assertEqual(during["batches"][0]["status"], "pending")
            self.assertEqual(self.rows(), [])
        self.pg.call(self.schema, "resume")
        audit = self.pg.call(self.schema, "audit", "--limit", "1")
        self.assertEqual(audit["published_sequence"], 1)
        self.assertEqual(audit["batches"][0]["status"], "published")
        self.assertEqual(audit["attempts"][0]["state"], "published")
        self.assertEqual(audit["attempts"][0]["sequence"], 1)
        self.assertNotIn(canary, json.dumps(audit))
        self.assertNotIn(str(self.pg.socket), json.dumps(audit))
        self.assertEqual(self.rows(), [(D1, 7, 1)])

    def test_init_refuses_partly_damaged_product_schema(self):
        history = sql.Identifier(self.schema, "accepted_history")
        with closing(self.pg.connect()) as db, db, db.cursor() as cursor:
            cursor.execute(
                sql.SQL("ALTER TABLE {} RENAME TO retained_history").format(history)
            )
        self.assertEqual(
            self.pg.call(self.schema, "init", expected=2)["code"], "invalid_state"
        )
        with closing(self.pg.connect()) as db, db.cursor() as cursor:
            cursor.execute(
                "SELECT to_regclass(%s), to_regclass(%s)",
                (f"{self.schema}.retained_history", f"{self.schema}.accepted_history"),
            )
            retained, recreated = cursor.fetchone()
            self.assertIsNotNone(retained)
            self.assertIsNone(recreated)
