"""Replay real installed MartReconcile against an isolated local PostgreSQL."""

import argparse
import json
import select
import signal
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from psycopg2 import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
from postgres import PORT, ROLE, Cluster

SCHEMA = "mr_demo"
EXPECTED = {
    "initial": [["2026-12-01", 10, 1], ["2026-12-03", 8, 1]],
    "late": [["2026-12-01", 16, 2], ["2026-12-03", 8, 1]],
    "move": [["2026-12-01", 16, 2], ["2026-12-02", 8, 1]],
    "cancel": [["2026-12-01", 16, 2]],
}


def direct_rows(cluster):
    with closing(cluster.connect()) as connection, connection.cursor() as cursor:
        cursor.execute(
            sql.SQL(
                "SELECT event_day, units, active_keys FROM {} ORDER BY event_day"
            ).format(sql.Identifier(SCHEMA, "daily_mart"))
        )
        return [[day.isoformat(), int(units), count] for day, units, count in cursor]


def stop_after_dbt(cluster, source, sequence):
    checkpoint = "before_publication"
    child = ROOT / "tests/fixtures/stop_at_boundary.py"
    with subprocess.Popen(
        [
            sys.executable,
            "-I",
            child,
            cluster.socket,
            str(PORT),
            ROLE,
            SCHEMA,
            checkpoint,
            source,
        ],
        cwd=cluster.root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            if not select.select([process.stdout], [], [], 40)[0]:
                raise AssertionError("The real dbt checkpoint timed out")
            if process.stdout.readline().strip() != checkpoint:
                raise AssertionError("The real dbt checkpoint was not reached")
            before = cluster.call(SCHEMA, "status")
            if (
                before["published_sequence"] != sequence - 1
                or before["accepted_sequence"] != sequence
                or direct_rows(cluster) != EXPECTED["initial"]
            ):
                raise AssertionError("The checkpoint exposed unpublished rows")
            with closing(cluster.connect()) as db, db.cursor() as cursor:
                cursor.execute(
                    sql.SQL(
                        "SELECT stage_schema FROM {} WHERE sequence = %s AND state = 'staged'"
                    ).format(sql.Identifier(SCHEMA, "run_attempts")),
                    (sequence,),
                )
                [(stage,)] = cursor.fetchall()
                cursor.execute(
                    sql.SQL("SELECT units::bigint, active_keys FROM {}").format(
                        sql.Identifier(stage, "daily_stage")
                    )
                )
                if cursor.fetchall() != [(16, 2)]:
                    raise AssertionError("Unexpected real staged rows")
            process.kill()
            status = process.wait(timeout=8)
            if status != -signal.SIGKILL:
                raise AssertionError("The task-owned child did not receive SIGKILL")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=8)
    return (
        {
            "checkpoint": checkpoint,
            "child_status": status,
            "before_sequence": before["published_sequence"],
            "pending_sequence": before["accepted_sequence"],
        },
        stage,
    )


def replay(cluster, *, verify_recovery=False):
    def call(*arguments, expected=0):
        return cluster.call(SCHEMA, *arguments, expected=expected)

    with closing(cluster.connect()) as db, db, db.cursor() as cursor:
        cursor.execute("CREATE SCHEMA unrelated_demo")
        cursor.execute("CREATE TABLE unrelated_demo.sentinel (value integer)")
        cursor.execute("INSERT INTO unrelated_demo.sentinel VALUES (176)")
    call("init")
    proofs = {}
    seen_models = set()
    for sequence, label in enumerate(("initial", "late", "move", "cancel"), start=1):
        source = ROOT / "examples" / "fixtures" / f"{label}.json"
        ingest = call("ingest", source)
        if ingest["sequence"] != sequence or ingest["status"] != "accepted":
            raise AssertionError("Wrong acceptance")
        if label == "late":
            error = call("reconcile", "--expect-sequence", str(sequence), expected=2)
            proofs["boundary_refusal"] = error["code"]
            if (
                direct_rows(cluster) != EXPECTED["initial"]
                or error["code"] != "boundary_mismatch"
            ):
                raise AssertionError(
                    "Pending state cannot represent a published snapshot"
                )
        if label == "late" and verify_recovery:
            interrupted, stage = stop_after_dbt(cluster, source, sequence)
        result = call("resume")
        if label == "late" and verify_recovery:
            audit = call("audit")
            recorded = any(
                row["sequence"] == sequence and row["state"] == "interrupted"
                for row in audit["attempts"]
            )
            with closing(cluster.connect()) as db, db.cursor() as cursor:
                cursor.execute("SELECT to_regnamespace(%s)", (stage,))
                stage_removed = cursor.fetchone() == (None,)
            if not recorded or not stage_removed:
                raise AssertionError("The original staged attempt was not reconciled")
            proofs["forced_interruption"] = {
                **interrupted,
                "after_sequence": result["published_sequence"],
                "recorded_interruption": recorded,
            }
        for attempt in result["applied"]:
            seen_models.update(attempt["models"])
        checked = call("reconcile", "--expect-sequence", str(sequence))
        observed = direct_rows(cluster)
        if observed != EXPECTED[label] or checked["differences"]:
            raise AssertionError("Direct SQL and independent oracle did not match")
        proofs[{"move": "moved", "cancel": "final"}.get(label, label) + "_rows"] = (
            observed
        )
        if label == "late":
            repeated = call("ingest", source)
            rejected = call(
                "ingest", ROOT / "examples/fixtures/conflict.json", expected=2
            )
            if (
                repeated["status"] != "replay"
                or repeated["sequence"] != sequence
                or rejected["code"] != "revision_conflict"
                or direct_rows(cluster) != observed
                or "private-authored-canary-776" in json.dumps(rejected)
            ):
                raise AssertionError("Replay or conflict altered published state")
            proofs["conflict"] = rejected["code"]
            proofs["exact_replay_sequence"] = repeated["sequence"]
    with closing(cluster.connect()) as db, db.cursor() as cursor:
        cursor.execute("SELECT value FROM unrelated_demo.sentinel")
        if cursor.fetchone() != (176,):
            raise AssertionError("Unrelated schema changed")
        cursor.execute("SHOW server_version")
        postgres = cursor.fetchone()[0]
    status = call("status")
    if status["accepted_sequence"] != 4 or status["published_sequence"] != 4:
        raise AssertionError("Unexpected final boundary")
    if seen_models != {
        "model.martreconcile.affected_days",
        "model.martreconcile.daily_stage",
    }:
        raise AssertionError("Expected dbt models did not execute")
    return {
        **proofs,
        "published_sequence": 4,
        "postgres": postgres,
        "dbt_executed": True,
        "independent_sql": True,
        "sentinel_retained": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-recovery",
        action="store_true",
        help="stop the owned child after dbt staging before publication",
    )
    args = parser.parse_args()
    with Cluster() as owned:
        result = replay(owned, verify_recovery=args.verify_recovery)
    print(json.dumps({**result, "cluster_cleaned": not owned.root.exists()}, indent=2))
