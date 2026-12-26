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

HINTS = {
    "invalid_input": "Check the batch schema and explicit private Unix socket settings.",
    "revision_conflict": "Inspect the existing revision and send a new higher version if needed.",
    "batch_conflict": "Replay the original batch unchanged or plan a new batch ID.",
    "busy": "Wait briefly and inspect status before retrying.",
    "dbt_failed": "Run check-dbt, inspect status and resume after correcting the local condition.",
    "connection_failed": "Check the owned PostgreSQL socket and local role.",
    "invalid_state": "Check the initialized owned namespace before making writes.",
    "reconciliation_failed": "Inspect the day differences and retain the current boundary. A boundary match is consistent with that batch being unapplied; an outside edit can look the same.",
    "boundary_mismatch": "Use the published sequence from status and reconcile that snapshot.",
}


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
    status = verbs.add_parser("status", help="inspect accepted and published sequences")
    status.add_argument("--format", choices=("json", "text"), default="json")
    verbs.add_parser("mart", help="read actual published daily rows")
    audit = verbs.add_parser(
        "audit", help="inspect bounded batch and materialization evidence"
    )
    audit.add_argument("--limit", type=int, default=20)
    reconcile = verbs.add_parser(
        "reconcile", help="compare with independent full replay"
    )
    reconcile.add_argument("--expect-sequence", type=int)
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
            case "audit":
                return app.audit(args.limit)
            case "reconcile":
                if args.expect_sequence is not None and args.expect_sequence < 0:
                    raise MartError("invalid_input")
                result = app.reconcile(args.expect_sequence)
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
            result = dispatch(args)
            if args.verb == "status" and args.format == "text":
                print(
                    f"Accepted {result['accepted_sequence']}\n"
                    f"Published {result['published_sequence']}\n"
                    f"Pending {result['pending']}"
                )
            else:
                print(json.dumps(result, separators=(",", ":")))
    except MartError as failure:
        print(
            json.dumps(
                {
                    "code": failure.code,
                    "hint": HINTS.get(
                        failure.code, "Inspect local status before retrying."
                    ),
                    **failure.details,
                },
                separators=(",", ":"),
            ),
            file=sys.stderr,
        )
        return 2
    return 0
