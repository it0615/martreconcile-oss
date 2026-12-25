"""Stop a hanging test part without touching any other PostgreSQL."""

import os
import subprocess
import sys
import time
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures"
sys.path.insert(0, str(FIXTURES))
from postgres import Cluster

HANG = f"""
import subprocess, sys, time, unittest
from pathlib import Path
sys.path.insert(0, {str(FIXTURES)!r})
from postgres import Cluster

class Hang(unittest.TestCase):
    def test_a_finishes(self):
        pass

    def test_b_hangs(self):
        with Cluster() as cluster:
            child = subprocess.Popen(["sleep", "600"])
            server = (cluster.data / "postmaster.pid").read_text().splitlines()[0]
            Path(__file__).with_name("pids").write_text(f"{{child.pid}} {{server}}")
            time.sleep(600)
"""
PASS = """
import unittest

class Pass(unittest.TestCase):
    def test_passes(self):
        pass
"""


def alive(pid):
    """Allow a moment for the system to reap a killed process."""
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        time.sleep(0.1)
    return True


class Runner(unittest.TestCase):
    def test_hanging_part_is_named_and_only_its_processes_stop(self):
        with Cluster() as other, TemporaryDirectory() as temporary:
            tests = Path(temporary)
            (tests / "test_hang.py").write_text(HANG)
            (tests / "test_pass.py").write_text(PASS)
            result = subprocess.run(
                [
                    *(sys.executable, "-B", ROOT / "scripts/run-tests.py"),
                    *("--tests", tests, "--timeout", "8"),
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn(
                "Failed: test_hang (timed out after 8 s in test_hang.Hang.test_b_hangs)",
                result.stderr,
            )
            self.assertIn("== test_pass: 1/1 tests", result.stdout)
            child, server = map(int, (tests / "pids").read_text().split())
            self.assertFalse(alive(child))
            self.assertFalse(alive(server))
            with closing(other.connect()) as db, db.cursor() as cursor:
                cursor.execute("SELECT 1")
                self.assertEqual(cursor.fetchone(), (1,))


if __name__ == "__main__":
    unittest.main()
