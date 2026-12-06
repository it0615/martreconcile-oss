#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python=${1:-python3}
"$python" -B -m unittest discover -s tests -v
git diff --check
git diff --cached --check
