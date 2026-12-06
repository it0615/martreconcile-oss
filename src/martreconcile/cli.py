"""Local MartReconcile command line."""

import argparse
import json
import sys
from importlib.metadata import version

from .dbt_runtime import check_dbt
from .errors import MartError


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="martreconcile", description="Local daily mart reconciliation"
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"martreconcile {version('martreconcile')}",
    )
    parser.add_subparsers(dest="verb").add_parser(
        "check-dbt",
        help="parse the actual installed PostgreSQL project without connecting",
    )
    args = parser.parse_args()
    try:
        if args.verb == "check-dbt":
            print(json.dumps(check_dbt()))
        else:
            parser.print_help()
    except MartError as failure:
        print(json.dumps({"code": failure.code}), file=sys.stderr)
        return 2
    return 0
