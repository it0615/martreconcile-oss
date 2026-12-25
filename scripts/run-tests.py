"""Run the suite as independent processes, a few at a time.

Every PostgreSQL test process owns a separate cluster and socket. The
run fails if the parts execute fewer tests than discovery finds.
"""

import argparse
import re
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def discover():
    """Map each part to its test count: single slow tests, whole fast modules."""
    counts = {}
    for case in cases(unittest.TestLoader().discover(str(ROOT / "tests"))):
        module = type(case).__module__
        if module == "unittest.loader":
            raise SystemExit(f"Cannot import {case.id()}")
        slow = module.startswith(("e2e.", "integration."))
        part = module, case.id() if slow else module
        counts[part] = counts.get(part, 0) + 1
    return counts


def run(part):
    module, name = part
    start = perf_counter()
    result = subprocess.run(
        [
            *(sys.executable, "-B", "-m", "unittest", "discover", "-v"),
            *("-s", "tests", "-p", module.rsplit(".", 1)[-1] + ".py", "-k", name),
        ],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    ran = re.search(r"^Ran (\d+) tests? in", result.stdout, re.MULTILINE)
    return result, int(ran[1]) if ran else 0, perf_counter() - start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    expected = discover()
    total, failed = 0, []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for part, (result, ran, elapsed) in zip(
            expected, pool.map(run, expected), strict=True
        ):
            print(f"== {part[1]}: {ran}/{expected[part]} tests, {elapsed:.1f} s")
            print(result.stdout, flush=True)
            total += ran
            if result.returncode or ran != expected[part]:
                failed.append(part[1])
    print(f"Ran {total} of {sum(expected.values())} tests in {len(expected)} parts")
    if failed:
        raise SystemExit(f"Failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
