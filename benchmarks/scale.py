"""Time every route on about 100,000 authored events and split the cost.

All routes read one shared accepted ledger, so each late batch is measured
against identical history. Data is synthetic.
"""

import argparse
import json
import platform
import random
import resource
import sys
from contextlib import closing
from datetime import date, timedelta
from importlib.metadata import version
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from psycopg2 import sql

import martreconcile.db as product
from martreconcile.dbt_runtime import invoke_dbt
from martreconcile.engine import MAX_EVENTS, normalize
from martreconcile.oracle import compare

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "fixtures"))
from postgres import PORT, ROLE, Cluster

ROUTES = ("watermark", "full", "candidate")
SCHEMA = "mr_scale"
START = date(2020, 1, 1)


class TimedStore(product.Store):
    """Time the product's own steps without changing them."""

    def __init__(self, config):
        self.spent = {}
        super().__init__(config)

    def timed(self, name, call, *arguments):
        start = perf_counter()
        try:
            return call(*arguments)
        finally:
            spent = perf_counter() - start
            self.spent[name] = self.spent.get(name, 0) + spent

    def _stage(self, sequence, stage):
        return self.timed("dbt", super()._stage, sequence, stage)

    def _truth(self, cursor, sequence):
        return self.timed("oracle", super()._truth, cursor, sequence)

    def _publish(self, sequence, stage):
        return self.timed("publish_and_oracle", super()._publish, sequence, stage)


def model_seconds(working):
    """Return the seconds dbt attributes to its models, excluding startup."""
    results = json.loads((working / "target/run_results.json").read_text())["results"]
    return sum(row["execution_time"] for row in results)


def upsert(key, revision, offset, units):
    return {
        "event_key": f"key-{key}",
        "revision": revision,
        "operation": "upsert",
        "event_day": (START + timedelta(days=offset)).isoformat(),
        "units": units,
    }


def batch(identifier, events):
    return normalize(
        json.dumps({"schema": 1, "batch_id": identifier, "events": events}).encode()
    )


def seed_batches(count, days, rng):
    for first in range(0, count, MAX_EVENTS):
        keys = range(first, min(first + MAX_EVENTS, count))
        yield batch(
            f"seed-{first}",
            [upsert(key, 1, key % days, rng.randrange(1001)) for key in keys],
        )


def late_batches(count, days, repetitions, rng):
    """One late event, then a full-size batch that moves keys on every day."""
    for number in range(repetitions):
        yield "sparse", batch(f"sparse-{number}", [upsert(count + number, 1, 0, 6)])
    size = min(MAX_EVENTS, count // repetitions)
    for number in range(repetitions):
        keys = range(number * size, (number + 1) * size)
        events = [upsert(key, 2, (key + 1) % days, rng.randrange(1001)) for key in keys]
        yield "dense", batch(f"dense-{number}", events)


def fetch(store, statement, *names):
    with store.connection, store.connection.cursor() as cursor:
        cursor.execute(sql.SQL(statement).format(*(sql.Identifier(*n) for n in names)))
        return cursor.fetchall()


def mart_rows(store, schema, table):
    found = fetch(
        store, "SELECT event_day, units, active_keys FROM {}", (schema, table)
    )
    return tuple(product.Daily(day, int(units), keys) for day, units, keys in found)


def run_baseline(store, route, sequence):
    """Build one comparison route, then check it as the product checks itself."""
    stage = SCHEMA + "_baseline"
    models = (
        ("baseline_full",)
        if route == "full"
        else ("baseline_delta", "baseline_" + route)
    )
    watermark = date.min
    if route == "watermark" and sequence > 1:
        exists = fetch(store, f"SELECT to_regclass('{stage}.{models[-1]}') IS NOT NULL")
        if exists[0][0]:
            [(watermark,)] = fetch(
                store, "SELECT max(event_day) FROM {}", (stage, models[-1])
            )
    start = perf_counter()
    with TemporaryDirectory(prefix="mart-scale-") as temporary:
        invoke_dbt(
            Path(temporary),
            store.config.dbt_profile(stage),
            "run",
            {
                "source_schema": SCHEMA,
                "batch_sequence": sequence,
                "watermark": watermark.isoformat(),
            },
            models=models,
        )
        built = perf_counter()
        in_models = model_seconds(Path(temporary))
    actual = mart_rows(store, stage, models[-1])
    with store.connection, store.connection.cursor() as cursor:
        before = store.spent.get("oracle", 0)
        differences = compare(store._truth(cursor, sequence), actual)
        oracle = store.spent["oracle"] - before
    if route == "full":
        inserted = len(actual)
    else:
        inserted = len(mart_rows(store, stage, "baseline_delta"))
    return {
        "dbt_ms": (built - start) * 1000,
        "dbt_models_ms": in_models * 1000,
        "oracle_ms": oracle * 1000,
        "publish_ms": 0.0,
        "total_ms": (built - start + oracle) * 1000,
        "mart_rows_written": inserted,
        "mart_rows": len(actual),
        "wrong_days": len(differences),
    }


def run_candidate(store, sequence):
    store.spent = {}
    in_models = []
    original = product.invoke_dbt

    def observed(working, *arguments, **options):
        original(working, *arguments, **options)
        in_models.append(model_seconds(working))

    product.invoke_dbt = observed
    try:
        start = perf_counter()
        report = store.resume()
        total = perf_counter() - start
    finally:
        product.invoke_dbt = original
    if [row["sequence"] for row in report["applied"]] != [sequence]:
        raise RuntimeError("The candidate did not publish exactly this batch")
    spent = dict(store.spent)
    actual = mart_rows(store, SCHEMA, "daily_mart")
    dates = set(report["applied"][0]["dates"])
    with store.connection, store.connection.cursor() as cursor:
        differences = compare(store._truth(cursor, sequence), actual)
    return {
        "dbt_ms": spent["dbt"] * 1000,
        "dbt_models_ms": in_models[0] * 1000,
        "oracle_ms": spent["oracle"] * 1000,
        "publish_ms": (spent["publish_and_oracle"] - spent["oracle"]) * 1000,
        "total_ms": total * 1000,
        "mart_rows_written": sum(row.day.isoformat() in dates for row in actual),
        "mart_rows": len(actual),
        "wrong_days": len(differences),
    }


def measure(cluster, count, days, repetitions):
    rng = random.Random(46168 + count)
    config = product.Config(cluster.socket, PORT, "postgres", ROLE, SCHEMA)
    rows = []
    with TimedStore(config) as store:
        store.init()
        start = perf_counter()
        for item in seed_batches(count, days, rng):
            sequence = store.ingest(item)["sequence"]
        ingest = perf_counter() - start
        start = perf_counter()
        store.resume()
        published = perf_counter() - start
        for route in ("watermark", "full"):
            run_baseline(store, route, sequence)
        for number, (workload, item) in enumerate(
            late_batches(count, days, repetitions, rng)
        ):
            sequence = store.ingest(item)["sequence"]
            analyze(store)
            offset = number % len(ROUTES)
            for route in (*ROUTES[offset:], *ROUTES[:offset]):
                measured = (
                    run_candidate(store, sequence)
                    if route == "candidate"
                    else run_baseline(store, route, sequence)
                )
                rows.append(
                    {
                        "route": route,
                        "workload": workload,
                        "repetition": number % repetitions + 1,
                        "batch_events": len(item.events),
                        "fingerprint": item.fingerprint,
                        **measured,
                    }
                )
        [(ledger,)] = fetch(
            store, "SELECT count(*) FROM {}", (SCHEMA, "accepted_history")
        )
    return {
        "seed_events": count,
        "days": days,
        "ledger_events_at_end": ledger,
        "seed_batches": -(-count // MAX_EVENTS),
        "seed_ingest_s": ingest,
        "seed_publish_s": published,
        "observations": rows,
    }


def analyze(store):
    """Refresh statistics before timing so autovacuum timing cannot favor a route."""
    with store.connection, store.connection.cursor() as cursor:
        cursor.execute("ANALYZE accepted_history")


def summarize(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["workload"], row["route"]), []).append(row)
    return [
        {
            "workload": workload,
            "route": route,
            "runs": len(group),
            "exact_runs": sum(row["wrong_days"] == 0 for row in group),
            "mart_rows_written": sorted({row["mart_rows_written"] for row in group}),
            **{
                f"{name}_p50": round(median(row[name] for row in group), 1)
                for name in group[0]
                if name.endswith("_ms")
            },
        }
        for (workload, route), group in groups.items()
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=int, default=100_000)
    parser.add_argument("--days", type=int, default=1_000)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if min(args.events, args.days, args.repetitions) < 1:
        parser.error("Choose positive sizes")
    with Cluster() as cluster:
        with closing(cluster.connect()) as db, db.cursor() as cursor:
            cursor.execute("SHOW server_version")
            [postgres] = cursor.fetchone()
        result = measure(cluster, args.events, args.days, args.repetitions)
    scale = 1 if sys.platform == "darwin" else 1024
    print(
        json.dumps(
            {
                "data": "synthetic",
                "platform": {
                    "postgres": postgres,
                    "dbt_core": version("dbt-core"),
                    "dbt_postgres": version("dbt-postgres"),
                    "python": platform.python_version(),
                    "os": platform.platform(),
                    "machine": platform.machine(),
                },
                "max_events_per_batch": MAX_EVENTS,
                "orchestrator_peak_rss_bytes": resource.getrusage(
                    resource.RUSAGE_SELF
                ).ru_maxrss
                * scale,
                **result,
                "summary": summarize(result["observations"]),
                "owned_cluster_cleaned": not cluster.root.exists(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
