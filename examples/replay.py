"""Replay real installed MartReconcile against an isolated local PostgreSQL."""

import json
import sys
from contextlib import closing
from pathlib import Path

from psycopg2 import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
from postgres import Cluster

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


def replay(cluster):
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
        result = call("resume")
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
    with Cluster() as owned:
        result = replay(owned)
    print(json.dumps({**result, "cluster_cleaned": not owned.root.exists()}, indent=2))
