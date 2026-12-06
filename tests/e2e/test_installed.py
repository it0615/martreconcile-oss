"""Use the installed wheel and actual bundled project outside the checkout."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class InstalledTests(unittest.TestCase):
    def test_cli_help_version_and_wheel_locations(self):
        with TemporaryDirectory() as working:
            result = subprocess.run(
                [sys.executable, "-I", "-m", "martreconcile", "--version"],
                cwd=working,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "martreconcile 0.1.0\n")
            console = Path(sys.executable).with_name("martreconcile")
            self.assertEqual(
                subprocess.check_output([console, "--version"], cwd=working, text=True),
                result.stdout,
            )
            self.assertIn(
                "usage: martreconcile",
                subprocess.check_output([console, "--help"], cwd=working, text=True),
            )
        import martreconcile

        package = Path(martreconcile.__file__).parent
        self.assertTrue(package.is_relative_to(sys.prefix))
        project = package / "dbt_project"
        for relative in (
            "dbt_project.yml",
            "models/daily_stage.sql",
            "models/sources.yml",
            "macros/batch_boundary.sql",
        ):
            self.assertTrue((project / relative).is_file(), relative)

    def test_packaged_dbt_project_parses_without_a_database(self):
        with TemporaryDirectory() as working:
            result = subprocess.run(
                [sys.executable, "-I", "-m", "martreconcile", "check-dbt"],
                cwd=working,
                capture_output=True,
                text=True,
                check=False,
                timeout=45,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        observed = json.loads(result.stdout)
        self.assertEqual(observed["dbt_core"], "1.12.8")
        self.assertEqual(observed["dbt_postgres"], "1.11.0")
        self.assertIn("model.martreconcile.daily_stage", observed["models"])
