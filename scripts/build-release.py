"""Build private release assets from a Git commit and the cached build backend."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def git(*arguments):
    return subprocess.check_output(["git", *arguments], cwd=ROOT)


def checksums(directory, delivered):
    with (directory / "SHA256SUMS").open("w", encoding="ascii") as manifest:
        for artifact in sorted(delivered):
            with artifact.open("rb") as raw:
                value = hashlib.file_digest(raw, "sha256").hexdigest()
            manifest.write(f"{value}  {artifact.name}\n")


def runtime_assets(source, assets, scratch, stem, env):
    if (
        platform.system() != "Darwin"
        or platform.machine() != "arm64"
        or sys.version_info[:2] != (3, 11)
    ):
        raise RuntimeError("Build the wheelhouse with macOS arm64 CPython 3.11")
    wheelhouse = scratch / "martreconcile-deps"
    wheelhouse.mkdir()
    build_env = scratch / "dependency-tools"
    subprocess.run([sys.executable, "-m", "venv", build_env], env=env, check=True)
    pip = [build_env / "bin/python", "-m", "pip", "--isolated"]
    public = ["--index-url", "https://pypi.org/simple", "--disable-pip-version-check"]
    subprocess.run(
        [
            *pip,
            "install",
            *public,
            "setuptools==84.1.0",
            "wheel==0.45.1",
            "packaging==26.4",
        ],
        cwd=scratch,
        env=env,
        check=True,
    )
    lock = source / "requirements.lock"
    subprocess.run(
        [
            *pip,
            "wheel",
            *public,
            "--no-build-isolation",
            "--require-hashes",
            "--only-binary=:all:",
            "--no-binary=dbt-core-experimental-parser",
            "--wheel-dir",
            wheelhouse,
            "-r",
            lock,
        ],
        cwd=scratch,
        env=env,
        check=True,
    )
    pinned = wheelhouse / lock.name
    shutil.copyfile(lock, pinned)
    wheels = sorted(wheelhouse.glob("*.whl"))
    if not wheels:
        raise RuntimeError("Wheelhouse preparation produced no wheels")
    details = wheelhouse / "WHEELHOUSE.json"
    details.write_text(
        json.dumps(
            {
                "os": platform.system(),
                "architecture": platform.machine(),
                "python": platform.python_version(),
                "wheels": [file.name for file in wheels],
                "build_tools": {
                    "setuptools": "84.1.0",
                    "wheel": "0.45.1",
                    "packaging": "26.4",
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    checksums(wheelhouse, [*wheels, pinned, details])
    archive = assets / f"{stem}-deps-macos-arm64-cp311.tar.gz"
    with tarfile.open(archive, "w:gz") as output:
        output.add(wheelhouse, arcname=wheelhouse.name)
    return archive


def build(reference, output, *, with_wheelhouse=False):
    commit = git("rev-parse", "--verify", f"{reference}^{{commit}}").decode().strip()
    project = tomllib.loads(git("show", f"{commit}:pyproject.toml").decode())["project"]
    stem = f"{project['name']}-{project['version']}"
    if output.exists():
        raise FileExistsError("Choose a new output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".release-", dir=output.parent) as scratch:
        scratch = Path(scratch)
        assets = scratch / "assets"
        assets.mkdir()
        source = assets / f"{stem}-source.tar.gz"
        with source.open("wb") as stream:
            subprocess.run(
                ["git", "archive", "--format=tar.gz", f"--prefix={stem}/", commit],
                cwd=ROOT,
                stdout=stream,
                check=True,
            )
        with tarfile.open(source) as archive:
            archive.extractall(scratch, filter="data")

        env = {
            **os.environ,
            "SOURCE_DATE_EPOCH": git("show", "-s", "--format=%ct", commit)
            .decode()
            .strip(),
        }
        wheelhouse = scratch / "wheelhouse"
        subprocess.run(
            ["uv", "build", "--offline", "--wheel", "--out-dir", wheelhouse],
            cwd=scratch / stem,
            env=env,
            check=True,
        )
        [wheel] = wheelhouse.glob("*.whl")
        wheel = wheel.rename(assets / wheel.name)
        delivered = [wheel, source]
        if with_wheelhouse:
            delivered.append(runtime_assets(scratch / stem, assets, scratch, stem, env))
        checksums(assets, delivered)
        assets.rename(output)
    return commit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", help="Git commit or annotated tag to package")
    parser.add_argument("output", type=Path, help="New directory to receive the assets")
    parser.add_argument(
        "--with-wheelhouse",
        action="store_true",
        help="Prepare the pinned macOS arm64 CPython 3.11 offline wheels",
    )
    args = parser.parse_args()
    print(
        build(
            args.reference, args.output.resolve(), with_wheelhouse=args.with_wheelhouse
        )
    )


if __name__ == "__main__":
    main()
