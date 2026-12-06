"""Measure real candidate and comparison dbt SQL on a disposable PostgreSQL."""

import argparse
import json
import platform
import random
import resource
import subprocess
import sys
from collections import Counter
from contextlib import closing
from datetime import date, timedelta
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from uuid import uuid4

from psycopg2 import sql

from martreconcile.db import Config, Store
from martreconcile.dbt_runtime import invoke_dbt
from martreconcile.engine import Event, normalize
from martreconcile.errors import MartError
from martreconcile.oracle import Daily, compare, rebuild

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "fixtures"))
from postgres import PORT, ROLE, Cluster

ROUTES = ("watermark", "full", "candidate")
D1, D2, D3 = "2026-12-01", "2026-12-02", "2026-12-03"


class ParallelTrial(Config):
    def dbt_profile(self, schema):
        return {**super().dbt_profile(schema), "threads": 2}


def event(key, revision, event_day=None, units=None):
    row = {
        "event_key": key,
        "revision": revision,
        "operation": "upsert" if event_day else "delete",
    }
    if event_day:
        row.update(event_day=event_day, units=units)
    return row


def batch(identifier, *rows):
    return normalize(
        json.dumps({"schema": 1, "batch_id": identifier, "events": rows}).encode()
    )


def semantic_batches():
    late = batch("late", event("C", 1, D1, 6))
    return (
        batch("initial", event("A", 1, D1, 10), event("B", 1, D3, 8)),
        late,
        batch("same-day", event("C", 2, D1, 7)),
        batch("move", event("B", 2, D2, 8)),
        batch("cancel", event("B", 4)),
        batch("out-of-order", event("B", 3, D3, 5)),
        batch("resurrect", event("B", 5, D1, 0)),
        late,
        batch("conflict", event("B", 3, D1, 55), event("ignored", 1, D1, 1)),
    )


def workload(count, days, changed):
    rng = random.Random(46168 + count)
    start = date(2027, 1, 1)
    seed = [
        event(
            f"key-{i}",
            1,
            (start + timedelta(days=i % days)).isoformat(),
            rng.randrange(1001),
        )
        for i in range(count)
    ]
    later = [
        event(
            f"key-{i}",
            2,
            (start + timedelta(days=(i + 1) % days)).isoformat(),
            seed[i]["units"],
        )
        for i in range(changed)
    ]
    later.append(event("late-extra", 1, start.isoformat(), 6))
    return batch("seed", *seed), batch("late", *later)


def truth(cluster, schema, sequence):
    with closing(cluster.connect()) as connection, connection.cursor() as cursor:
        cursor.execute(
            sql.SQL(
                "SELECT event_key, revision, operation, event_day, units FROM {} "
                "WHERE accepted_sequence <= %s"
            ).format(sql.Identifier(schema, "accepted_history")),
            (sequence,),
        )
        return rebuild(Event(*row) for row in cursor)


def rows(cluster, schema, table):
    with closing(cluster.connect()) as connection, connection.cursor() as cursor:
        cursor.execute(
            sql.SQL(
                "SELECT event_day, units, active_keys FROM {} ORDER BY event_day"
            ).format(sql.Identifier(schema, table))
        )
        return tuple(Daily(day, int(units), count) for day, units, count in cursor)


def seconds(start):
    return (perf_counter_ns() - start) / 1_000_000


def cpu(who):
    usage = resource.getrusage(who)
    return (usage.ru_utime + usage.ru_stime) * 1000


def materialize(cluster, app, route, sequence, stage, prior):
    if route.startswith("candidate"):
        published = app.resume()
        [batch_report] = published["applied"]
        return (
            rows(cluster, app.config.schema, "daily_mart"),
            batch_report["dates"],
            batch_report["models"],
        )
    if route == "full":
        model = "baseline_full"
        selected = (model,)
    else:
        model = "baseline_watermark"
        selected = ("baseline_delta", model)
    watermark = prior[-1].day.isoformat() if prior else "0001-01-01"
    with TemporaryDirectory(prefix="mart-baseline-") as temporary:
        root = Path(temporary)
        invoke_dbt(
            root,
            app.config.dbt_profile(stage),
            "run",
            {
                "source_schema": app.config.schema,
                "batch_sequence": sequence,
                "watermark": watermark,
            },
            models=selected,
        )
        receipt = json.loads((root / "target/run_results.json").read_text())
        successful = sorted(
            item["unique_id"]
            for item in receipt["results"]
            if item["status"] == "success"
        )
        if successful != sorted(f"model.martreconcile.{name}" for name in selected):
            raise MartError("dbt_failed")
    observed = rows(cluster, stage, model)
    delta = observed if route == "full" else rows(cluster, stage, "baseline_delta")
    return observed, [row.day.isoformat() for row in delta], successful


def observe(cluster, route, dataset, batches, repetition):
    source = f"mr_b{uuid4().hex[:10]}"
    config_class = ParallelTrial if route == "candidate-two" else Config
    config = config_class(cluster.socket, PORT, "postgres", ROLE, source)
    stage = source + "_baseline"
    records = []
    actual = ()
    published = 0
    with Store(config) as app:
        app.init()
        for item in batches:
            staged_days = []
            models = []
            acceptance_start = perf_counter_ns()
            try:
                acceptance = app.ingest(item)
            except MartError as failure:
                status = failure.code
                acceptance = None
            acceptance_ms = seconds(acceptance_start)
            start = perf_counter_ns()
            own_cpu = cpu(resource.RUSAGE_SELF)
            child_cpu = cpu(resource.RUSAGE_CHILDREN)
            if acceptance is not None:
                status = acceptance["status"]
                if status != "replay":
                    try:
                        next_boundary = acceptance["sequence"]
                        actual, staged_days, models = materialize(
                            cluster, app, route, next_boundary, stage, actual
                        )
                        published = next_boundary
                        status = "completed"
                    except (MartError, OSError, subprocess.SubprocessError):
                        status = "error"
            elapsed = seconds(start)
            own_elapsed = cpu(resource.RUSAGE_SELF) - own_cpu
            child_elapsed = cpu(resource.RUSAGE_CHILDREN) - child_cpu
            expected = truth(cluster, source, published)
            differences = compare(expected, actual)
            records.append(
                {
                    "route": route,
                    "workload": dataset,
                    "repetition": repetition,
                    "batch_id": item.batch_id,
                    "fingerprint": item.fingerprint,
                    "status": status,
                    "batch_size": len(item.events),
                    "published_sequence": published,
                    "accepted_sequence": app.status()["accepted_sequence"],
                    "models": models,
                    "rewritten_dates": staged_days,
                    "oracle": [row.public() for row in expected],
                    "actual": [row.public() for row in actual],
                    "difference_counts": dict(
                        Counter(diff.kind for diff in differences)
                    ),
                    "matched": not differences,
                    "elapsed_ms": elapsed,
                    "ingest_ms": acceptance_ms,
                    "app_cpu_ms": own_elapsed,
                    "child_cpu_ms": child_elapsed,
                }
            )
    return records


def detector_controls():
    first, second = date.fromisoformat(D1), date.fromisoformat(D2)
    base = (Daily(first, 16, 2),)
    cases = (
        ("missing", ()),
        ("extra", (*base, Daily(second, 0, 1))),
        ("different", (Daily(first, 16, 3),)),
    )
    return [
        {
            "expected_kind": kind,
            "observed_kind": differences[0].kind if differences else None,
            "matched": [diff.kind for diff in differences] == [kind],
        }
        for kind, changed in cases
        for differences in [compare(base, changed)]
    ]


def run(repetitions):
    timed = []
    warmup = []
    semantics = []
    with Cluster() as cluster:
        for route in ROUTES:
            semantics.extend(observe(cluster, route, "semantic", semantic_batches(), 1))
        for label, count, days, changed in (
            ("sparse", 80, 16, 0),
            ("dense", 800, 40, 80),
        ):
            batches = workload(count, days, changed)
            for repetition in range(repetitions):
                offset = repetition % len(ROUTES)
                for route in (*ROUTES[offset:], *ROUTES[:offset]):
                    first, last = observe(
                        cluster, route, label, batches, repetition + 1
                    )
                    warmup.append(first)
                    timed.append(last)
                if label == "dense":
                    first, last = observe(
                        cluster, "candidate-two", label, batches, repetition + 1
                    )
                    warmup.append(first)
                    timed.append(last)
        with closing(cluster.connect()) as db, db.cursor() as cursor:
            cursor.execute("SHOW server_version")
            postgres = cursor.fetchone()[0]
    metadata = {
        "postgres": postgres,
        "dbt_core": version("dbt-core"),
        "dbt_postgres": version("dbt-postgres"),
        "python": platform.python_version(),
        "os": platform.platform(),
        "machine": platform.machine(),
    }
    if sys.platform == "darwin":
        for code, key in (
            ("machdep.cpu.brand_string", "cpu"),
            ("hw.memsize", "ram_bytes"),
        ):
            metadata[key] = subprocess.check_output(
                ["sysctl", "-n", code], text=True
            ).strip()
    units = 1 if sys.platform == "darwin" else 1024
    metadata["orchestrator_peak_rss_bytes"] = (
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * units
    )
    metadata["waited_children_peak_rss_bytes_cumulative"] = (
        resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * units
    )
    return {
        "platform": metadata,
        "warmup": warmup,
        "semantic": semantics,
        "timed": timed,
        "controls": detector_controls(),
        "owned_cluster_cleaned": not cluster.root.exists(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("Choose at least one repetition")
    data = run(args.repetitions)
    print(json.dumps(data, indent=2))
    if any(
        row["status"] == "error"
        for group in ("semantic", "timed", "warmup")
        for row in data[group]
    ):
        raise SystemExit(1)
