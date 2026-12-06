"""Validate release assets made from an exact commit outside the checkout."""

import hashlib
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless((ROOT / ".git").exists(), "Building release assets requires Git")
class ReleaseAssets(unittest.TestCase):
    def test_archive_exact_commit_and_install_wheel_offline(self):
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        with tempfile.TemporaryDirectory() as temporary:
            clean = Path(temporary)
            dist = clean / "assets"
            script = ROOT / "scripts/build-release.py"
            self.assertTrue(script.is_file(), "Release builder is missing")
            subprocess.run(
                [sys.executable, script, commit, dist], cwd=clean, check=True
            )
            self.assertEqual(
                {path.name for path in dist.iterdir()},
                {
                    "martreconcile-0.1.0-py3-none-any.whl",
                    "martreconcile-0.1.0-source.tar.gz",
                    "SHA256SUMS",
                },
            )
            [wheel] = dist.glob("*.whl")
            [source] = dist.glob("*.tar.gz")
            sums = dict(
                line.split(maxsplit=1)[::-1]
                for line in (dist / "SHA256SUMS").read_text().splitlines()
            )
            self.assertEqual(set(sums), {wheel.name, source.name})
            for artifact in (wheel, source):
                self.assertEqual(
                    sums[artifact.name],
                    hashlib.sha256(artifact.read_bytes()).hexdigest(),
                )
            files = (
                subprocess.check_output(
                    ["git", "ls-tree", "-r", "--name-only", "-z", commit], cwd=ROOT
                )
                .decode()
                .strip("\0")
                .split("\0")
            )
            with tarfile.open(source) as tar:
                prefix = "martreconcile-0.1.0/"
                archive = {
                    member.name.removeprefix(prefix): member
                    for member in tar
                    if not member.isdir()
                }
                self.assertEqual(set(archive), set(files))
                for name, member in archive.items():
                    self.assertTrue(member.isfile(), name)
                    blob = subprocess.check_output(
                        ["git", "show", f"{commit}:{name}"], cwd=ROOT
                    )
                    self.assertEqual(tar.extractfile(member).read(), blob)
            venv = clean / "venv"
            env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
            subprocess.run(
                [
                    "uv",
                    "sync",
                    "--offline",
                    "--locked",
                    "--no-dev",
                    "--no-install-project",
                    "--python",
                    sys.executable,
                ],
                cwd=ROOT,
                env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(venv)},
                check=True,
            )
            python = venv / "bin/python"
            subprocess.run(
                [
                    "uv",
                    "pip",
                    "install",
                    "--offline",
                    "--no-index",
                    "--no-deps",
                    "--python",
                    python,
                    wheel,
                ],
                cwd=clean,
                check=True,
            )
            found = subprocess.check_output(
                [python, "-I", "-m", "martreconcile", "--version"],
                cwd=clean,
                env=env,
                text=True,
            )
            self.assertEqual(found, "martreconcile 0.1.0\n")
            artifact = subprocess.check_output(
                [python, "-I", "-m", "martreconcile", "check-dbt"],
                cwd=clean,
                env=env,
                text=True,
            )
            self.assertIn("model.martreconcile.daily_stage", artifact)
            self.assertIn("1.11.0", artifact)
