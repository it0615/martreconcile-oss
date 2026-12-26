"""Run the suite as independent processes, a few at a time.

Every PostgreSQL test process owns a separate cluster and socket. The
run fails if the parts execute fewer tests than discovery finds, or if a part
exceeds its timeout.
"""

import argparse
import os
import re
import signal
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = set()


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def discover(tests):
    """Map each part to its test count: single slow tests, whole fast modules."""
    counts = {}
    for case in cases(unittest.TestLoader().discover(str(tests))):
        module = type(case).__module__
        if module == "unittest.loader":
            raise SystemExit(f"Cannot import {case.id()}")
        slow = module.startswith(("e2e.", "integration."))
        part = module, case.id() if slow else module
        counts[part] = counts.get(part, 0) + 1
    return counts


def stop_clusters(directory):
    """Stop PostgreSQL left by a killed part; it runs outside the part's group."""
    for pidfile in Path(directory).glob("*/data/postmaster.pid"):
        subprocess.run(
            ["pg_ctl", "-D", pidfile.parent, "-m", "immediate", "-w", "stop"],
            env={**os.environ, "LC_ALL": "C"},
            capture_output=True,
            check=False,
            timeout=30,
        )


def kill_group(process):
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)


def run(part, tests, timeout):
    """Return the output, test count, seconds and failure reason of one part."""
    module, name = part
    start = perf_counter()
    reason = None
    with TemporaryDirectory(prefix="mr-t-", dir="/tmp") as clusters:
        process = subprocess.Popen(
            [
                *(sys.executable, "-B", "-m", "unittest", "discover", "-v", "-s"),
                *(tests, "-p", module.rsplit(".", 1)[-1] + ".py", "-k", name),
            ],
            cwd=ROOT,
            env={**os.environ, "MART_TEST_CLUSTERS": clusters},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
        ACTIVE.add(process)
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            kill_group(process)
            stop_clusters(clusters)
            output, _ = process.communicate()
            started = re.findall(r"^test\w* \(([^)]+)\)", output, re.MULTILINE)
            where = started[-1] if started else "setup"
            reason = f"timed out after {timeout:g} s in {where}"
        finally:
            ACTIVE.discard(process)
            stop_clusters(clusters)
    ran = re.search(r"^Ran (\d+) tests? in", output, re.MULTILINE)
    if reason is None and process.returncode:
        reason = f"exit {process.returncode}"
    return output, int(ran[1]) if ran else 0, perf_counter() - start, reason


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--tests", type=Path, default=ROOT / "tests")
    parser.add_argument(
        "--timeout",
        type=float,
        default=300,
        help="seconds allowed for each part (the slowest normally takes under 35)",
    )
    args = parser.parse_args()
    expected = discover(args.tests)
    total, failed = 0, []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            part: pool.submit(run, part, args.tests, args.timeout) for part in expected
        }
        try:
            for part, future in futures.items():
                output, ran, elapsed, reason = future.result()
                print(f"== {part[1]}: {ran}/{expected[part]} tests, {elapsed:.1f} s")
                print(output, flush=True)
                total += ran
                if reason is None and ran != expected[part]:
                    reason = "missing tests"
                if reason:
                    failed.append(f"{part[1]} ({reason})")
        except BaseException:
            # Parts have their own process groups, so Ctrl-C does not reach them.
            pool.shutdown(wait=False, cancel_futures=True)
            for process in tuple(ACTIVE):
                kill_group(process)
            raise
    print(f"Ran {total} of {sum(expected.values())} tests in {len(expected)} parts")
    if failed:
        raise SystemExit(f"Failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
