"""Recalculate semantic and timed denominators from the raw benchmark rows."""

import argparse
import json
from collections import defaultdict
from math import ceil
from pathlib import Path
from statistics import median


def summarize(data):
    timing = defaultdict(list)
    for row in data["timed"]:
        timing[row["route"], row["workload"]].append(row)
    timed = []
    for (route, workload), attempts in sorted(timing.items()):
        complete = [row for row in attempts if row["status"] == "completed"]
        times = sorted(row["elapsed_ms"] for row in complete)
        elapsed = sum(row["elapsed_ms"] for row in attempts) / 1000
        timed.append(
            {
                "route": route,
                "workload": workload,
                "attempts": len(attempts),
                "completed": len(complete),
                "matched": sum(row["matched"] for row in complete),
                "p50_ms": median(times) if times else None,
                "p95_ms": times[ceil(0.95 * len(times)) - 1] if times else None,
                "batches_per_second": len(complete) / elapsed if elapsed else None,
                "dbt_child_cpu_p50_ms": (
                    median(row["child_cpu_ms"] for row in complete)
                    if complete and all("child_cpu_ms" in row for row in complete)
                    else None
                ),
                "application_cpu_p50_ms": (
                    median(row["app_cpu_ms"] for row in complete)
                    if complete and all("app_cpu_ms" in row for row in complete)
                    else None
                ),
            }
        )
    semantic = {}
    for row in data["semantic"]:
        group = semantic.setdefault(
            row["route"],
            {
                "accepted": 0,
                "replayed": 0,
                "rejected": 0,
                "errors": 0,
                "matched": 0,
                "missing": 0,
                "extra": 0,
                "different": 0,
            },
        )
        if row["status"] == "completed":
            group["accepted"] += 1
            group["matched"] += row["matched"]
            for key, value in row.get("difference_counts", {}).items():
                group[key] += value
        elif row["status"] in {"revision_conflict", "batch_conflict"}:
            group["rejected"] += 1
        elif row["status"] == "replay":
            group["replayed"] += 1
        else:
            group["errors"] += 1
    return {
        "timed": timed,
        "semantic": semantic,
        "controls_passed": sum(row["matched"] for row in data["controls"]),
        "controls_attempted": len(data["controls"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(json.loads(args.raw.read_text())), indent=2))


if __name__ == "__main__":
    main()
