#!/bin/sh
# Prepare a disposable Ubuntu CI host for scripts/ci.sh, which runs offline.
# The system PostgreSQL service is never used: tests start their own clusters.
set -eu
cd "$(dirname "$0")/.."
ci_python=${1:-python3.11}
sudo=$([ "$(id -u)" -eq 0 ] || echo sudo)

$sudo apt-get update -qq
$sudo apt-get install -y -qq postgresql-common ca-certificates
$sudo sed -ri 's/^#?(create_main_cluster) .*$/\1 = false/' /etc/postgresql-common/createcluster.conf
$sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y
$sudo apt-get install -y -qq postgresql-17

PATH="$HOME/.local/bin:/usr/lib/postgresql/17/bin:$PATH"
export PATH
if [ -n "${GITHUB_PATH:-}" ]; then
    printf '%s\n' "$HOME/.local/bin" /usr/lib/postgresql/17/bin >>"$GITHUB_PATH"
fi
uv python install "${ci_python#python}"
# Fill the uv cache with the locked dependencies and the pinned build backend.
primed=$(mktemp -d)
UV_PROJECT_ENVIRONMENT="$primed/venv" uv sync --locked --no-install-project --python "$ci_python"
uv build --python "$ci_python" --out-dir "$primed/dist"
rm -rf "$primed"
