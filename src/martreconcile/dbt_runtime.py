"""Execute dbt with the installed project and private explicit configuration."""

import json
import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

from .errors import MartError

PROJECT = Path(__file__).with_name("dbt_project")


def invoke_dbt(
    working: Path,
    profile: dict[str, object],
    command: str,
    variables: dict[str, object],
    *,
    models: tuple[str, ...] = (),
) -> None:
    (working / "profiles.yml").write_text(
        json.dumps(
            {"martreconcile": {"target": "local", "outputs": {"local": profile}}}
        ),
        encoding="utf-8",
    )
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("DBT_", "PG"))
        and name not in {"PYTHONPATH", "PYTHONHOME"}
    }
    environment["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    environment["DO_NOT_TRACK"] = "1"
    empty_passfile = working / "pgpass"
    empty_passfile.touch(mode=0o600)
    environment["PGPASSFILE"] = str(empty_passfile)
    environment["PGOPTIONS"] = "-c statement_timeout=60000 -c lock_timeout=5000"
    selector = ("--select", *models) if models else ()
    process = subprocess.run(
        [
            Path(sys.executable).with_name("dbt"),
            command,
            "--quiet",
            "--no-use-colors",
            "--no-partial-parse",
            "--project-dir",
            PROJECT,
            "--profiles-dir",
            working,
            "--target-path",
            working / "target",
            "--log-path",
            working / "logs",
            "--vars",
            json.dumps(variables),
            *selector,
        ],
        cwd=working,
        capture_output=True,
        timeout=90,
        check=False,
        env=environment,
    )
    if process.returncode != 0:
        raise MartError("dbt_failed")


def manifest(working: Path) -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads((working / "target/manifest.json").read_text(encoding="utf-8")),
    )


def check_dbt() -> dict[str, object]:
    with TemporaryDirectory(prefix="mart-dbt-check-") as temporary:
        working = Path(temporary)
        profile: dict[str, object] = {
            "type": "postgres",
            "host": str(working / "unused-socket"),
            "port": 5432,
            "user": "not_connected",
            "dbname": "not_connected",
            "schema": "mart_stage",
            "threads": 1,
            "password": "",
        }
        try:
            invoke_dbt(working, profile, "parse", {})
            info = manifest(working)
        except (OSError, ValueError, subprocess.SubprocessError):
            raise MartError("dbt_failed") from None
        return {
            "dbt_core": version("dbt-core"),
            "dbt_postgres": version("dbt-postgres"),
            "models": sorted(
                node for node in info["nodes"] if node.startswith("model.")
            ),
        }
