"""Start the owned PostgreSQL whatever locale the caller's shell exports."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
LOCALE_NAMES = ("LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "LC_MESSAGES")
START = """
import sys
from contextlib import closing
sys.path.insert(0, sys.argv[1])
from postgres import Cluster
with Cluster() as cluster, closing(cluster.connect()) as db, db.cursor() as cursor:
    cursor.execute("SHOW server_encoding")
    print(cursor.fetchone()[0])
"""


class ClusterLocale(unittest.TestCase):
    def test_owned_cluster_starts_without_a_usable_inherited_locale(self):
        # macOS PostgreSQL 17 stops with "postmaster became multithreaded
        # during startup" when no locale variable is exported.
        clean = {k: v for k, v in os.environ.items() if k not in LOCALE_NAMES}
        for label, exported in (
            ("unset", {}),
            ("bare LC_CTYPE", {"LC_CTYPE": "UTF-8"}),
            ("unknown name", {"LC_ALL": "xx_YY.UTF-8"}),
        ):
            with self.subTest(label):
                result = subprocess.run(
                    [sys.executable, "-I", "-c", START, FIXTURES],
                    env={**clean, **exported},
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "UTF8\n")

    def test_server_locale_is_explicit_and_portable(self):
        # The start failure is macOS-only, so Linux needs its own guard.
        sys.path.insert(0, str(FIXTURES))
        from postgres import server_environment

        self.assertEqual(server_environment({"PATH": "/bin"})["LC_ALL"], "C")
        self.assertEqual(server_environment({"LC_ALL": "xx_YY.UTF-8"})["LC_ALL"], "C")


if __name__ == "__main__":
    unittest.main()
