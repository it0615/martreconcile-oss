#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
project="martreconcile-check-$$"
trap 'docker image rm "$project-martreconcile" >/dev/null 2>&1 || true' EXIT
docker compose --project-name "$project" build
console=$(docker compose --project-name "$project" run --rm -T martreconcile --version)
module=$(docker compose --project-name "$project" run --rm -T --entrypoint python martreconcile -m martreconcile --version)
[ "$console" = "$module" ]
printf '%s\n' "$console"
docker compose --project-name "$project" run --rm -T martreconcile check-dbt
docker compose --project-name "$project" run --rm -T --entrypoint python martreconcile -c '
import os
from pathlib import Path

assert os.getuid() == 65534
assert os.statvfs("/").f_flag & os.ST_RDONLY
active = {entry.parent.name for entry in Path("/sys/class/net").glob("*/flags")
          if int(entry.read_text(), 16) & 1}
assert active == {"lo"}
state = Path("/state")
assert state.stat().st_mode & 0o777 == 0o700
(state / "local-test").write_text("state is writable")
assert not Path("/build").exists()
print("non-root UID, read-only root, loopback-only runtime, private writable state")
'
