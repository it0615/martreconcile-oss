"""Local MartReconcile command line."""

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path
from typing import NoReturn

from .db import Config, Store
from .dbt_runtime import check_dbt
from .engine import read_batch
from .errors import MartError


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise MartError("invalid_input")


def parser() -> Parser:
    command = Parser(
        prog="martreconcile", description="Local daily mart reconciliation"
    )
    command.add_argument(
        "--version",
        action="version",
        version=f"martreconcile {version('martreconcile')}",
    )
    command.add_argument("--socket", type=Path)
    command.add_argument("--port", type=int, default=5432)
    command.add_argument("--database")
    command.add_argument("--user")
    command.add_argument("--schema")
    verbs = command.add_subparsers(dest="verb")
    verbs.add_parser(
        "check-dbt", help="parse the bundled PostgreSQL project without connecting"
    )
    verbs.add_parser("init", help="provision an owned state namespace")
    verbs.add_parser("ingest", help="accept immutable revisions").add_argument(
        "file", type=Path
    )
    verbs.add_parser("resume", help="publish pending dbt batches")
    verbs.add_parser("status", help="inspect accepted and published sequences")
    verbs.add_parser("mart", help="read actual published daily rows")
    verbs.add_parser("reconcile", help="compare with independent full replay")
    return command


def dispatch(args: argparse.Namespace) -> dict[str, object]:
    if args.verb == "check-dbt":
        return check_dbt()
    if any(
        value is None for value in (args.socket, args.database, args.user, args.schema)
    ):
        raise MartError("invalid_input")
    config = Config(args.socket, args.port, args.database, args.user, args.schema)
    with Store(config) as app:
        match args.verb:
            case "init":
                return app.init()
            case "ingest":
                return app.ingest(read_batch(args.file))
            case "resume":
                return app.resume()
            case "status":
                return app.status()
            case "mart":
                return app.mart()
            case "reconcile":
                result = app.reconcile()
                if result["differences"]:
                    raise MartError("reconciliation_failed", **result)
                return result
    raise MartError("invalid_input")


def main() -> int:
    command = parser()
    try:
        args = command.parse_args()
        if args.verb is None:
            command.print_help()
        else:
            print(json.dumps(dispatch(args), separators=(",", ":")))
    except MartError as failure:
        print(
            json.dumps(
                {"code": failure.code, **failure.details}, separators=(",", ":")
            ),
            file=sys.stderr,
        )
        return 2
    return 0
