#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
ci_python=${1:-python3.11}
ci_tmp=$(mktemp -d)
trap 'python3 -c "from shutil import rmtree; import sys; rmtree(sys.argv[1], ignore_errors=True)" "$ci_tmp"' EXIT
unset PYTHONPATH PYTHONHOME
export PYTHONNOUSERSITE=1
export UV_PROJECT_ENVIRONMENT="$ci_tmp/tooling"

"$ci_python" --version
uv sync --offline --locked --no-install-project --python "$ci_python"
"$UV_PROJECT_ENVIRONMENT/bin/ruff" check src tests benchmarks scripts examples
"$UV_PROJECT_ENVIRONMENT/bin/ruff" format --check src tests benchmarks scripts examples
"$UV_PROJECT_ENVIRONMENT/bin/mypy" src
PYTHONPYCACHEPREFIX="$ci_tmp/pycache" "$ci_python" -m compileall -q src tests
uv build --offline --python "$ci_python" --out-dir "$ci_tmp/dist"
UV_PROJECT_ENVIRONMENT="$ci_tmp/venv" uv sync --offline --locked --no-dev --no-install-project --python "$ci_python"
uv pip install --offline --no-index --no-deps --python "$ci_tmp/venv/bin/python" "$ci_tmp"/dist/*.whl
"$ci_tmp/venv/bin/python" -B -m unittest discover -s tests -v
if [ -e .git ]; then
    git diff --check
    git diff --cached --check
fi
