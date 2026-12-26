# Local deployment assumptions

Use on a trusted local PostgreSQL instance with a task-owned database or namespace and a private Unix socket. Give the operator role only its required database and namespace privileges. Run evaluation with a disposable task-owned test server, TCP listening disabled, and authored fixtures. Existing PostgreSQL services remain outside the validation scope.

The Python package will include a fixed dbt project with PostgreSQL adapter dependencies. On-prem installation uses an independently verified wheel and a wheelhouse prepared for the target Python and platform. Docker-only package checks and actual local dbt/PostgreSQL integration will be recorded separately. No application command accepts arbitrary SQL or remote connection credentials.

See [commands and snapshots](SPEC.md#operator-commands-and-read-boundaries) and [phase verification](PROGRESS.md).

## Package and verification commands

The distribution supports Python 3.11 or newer. The checked endpoints are CPython 3.11 and 3.13. The runtime uses dbt-core 1.12.8, dbt-postgres 1.11.0 and psycopg2-binary 2.9.13 from the pinned dependency lock. The actual reference PostgreSQL runtime is 17.x. Prepare wheels for the target architecture on a build host before offline installation. The projected source uses locked transitive hashes in `requirements.lock`.

```sh
uv sync --locked --no-install-project --python python3.11
uv sync --locked --no-install-project --python python3.13
./scripts/ci.sh python3.11
./scripts/ci.sh python3.13
./scripts/container-smoke.sh
```

The [hosted workflow](../.github/workflows/hosted-ci.yml) runs the same `ci.sh` on Ubuntu 24.04 for pull requests and pushes to main, after `scripts/hosted-setup.sh` installs PostgreSQL 17 on that disposable host. Do not run that setup script on a workstation. The self-hosted workflow stays available on demand.

Cache preparation may access the package index. CI installs into a fresh venv from its build and cache with network access disabled, then verifies the actual bundled dbt project parser and adapter. The container build needs the base image and pinned wheel dependencies. Runtime installation and container execution use no network. Container checks run under UID 65534 with a read-only root and a private tmpfs. dbt uses a private container IPC namespace for its adapter semaphore. Parse accesses no database.

## PostgreSQL publication scope

Set explicit `--socket`, `--port`, `--database`, `--user` and `--schema` before subcommands. The socket directory and socket must be owned by the current OS user, and the directory must be private. Schema names begin with `mr_` and contain 1–20 subsequent lowercase ASCII letters, digits or underscores. Use a task-owned database or namespace. The PostgreSQL role needs permission to create its managed schema and private working schemas. A pre-existing schema without the current owner's product marker is rejected.

Use `init` once for the owned schema. Ingest a local batch with `ingest FILE`, then run `resume`. Actual installed dbt runs the fixed affected-day and daily replacement models through a bounded child with PostgreSQL statement and lock timeouts. The application checks the tentative whole mart against independent full truth before committing daily rows and progress together. Read `status`, `mart` and `reconcile` for the accepted/published boundary, observed rows and independent exact comparison. A later resume processes only sequences beyond the durable published marker.

## Inspect the workflow

For the shortest isolated demonstration, install the package and run `python -I examples/replay.py` from the source tree. It owns the temporary server, validates authored batches in [the source examples](../examples/fixtures), reads the mart from a separate connection and stops its completed cluster. It needs PostgreSQL 17 binaries on PATH and the installed package's dbt adapter. The test role is generated for its own private socket. The runner sets `LC_ALL=C` for its server. When you start your own PostgreSQL 17 on macOS from a shell with neither `LC_ALL` nor `LANG`, set one first, or the server stops with `postmaster became multithreaded during startup`.

For manual operation against a separately provisioned owned local PostgreSQL, set `MART_SOCKET`, `MART_PORT`, `MART_DB` and `MART_ROLE` to that instance. Use an owned schema such as `mr_demo`.

```sh
mr() {
  martreconcile --socket "$MART_SOCKET" --port "$MART_PORT" \
    --database "$MART_DB" --user "$MART_ROLE" --schema mr_demo "$@"
}
mr check-dbt
mr init
mr ingest examples/fixtures/initial.json
mr resume
mr mart
mr ingest examples/fixtures/late.json
mr status --format text
mr resume
mr reconcile --expect-sequence 2
mr ingest examples/fixtures/move.json
mr resume
mr ingest examples/fixtures/cancel.json
mr resume
mr reconcile --expect-sequence 4
psql -X -h "$MART_SOCKET" -p "$MART_PORT" -U "$MART_ROLE" -d "$MART_DB" \
  -c 'SELECT event_day, units, active_keys FROM mr_demo.daily_mart ORDER BY event_day'
```

A replay of `late.json` returns the original sequence 2. The authored `conflict.json` uses that event's key/revision with a changed body and fails atomically. `resume` returns the affected dates and observed model identities. `reconcile --expect-sequence N` refuses a comparison at a different published boundary. Reconcile errors retain the recorded boundary and list missing, extra or different date rows when data differs.

If PostgreSQL is unavailable, verify its private socket and the owned role. If dbt fails, run `check-dbt`, inspect the pending sequence and rerun `resume` after the local issue is fixed. If reconciliation fails, preserve the namespace and inspect the stated date set and boundary before applying more data. The disposable demo cleans its cluster. For a manual run retain or remove only the operator-owned schema under its normal maintenance procedure. No published case in this guide uses customer data or supports measured human usability.

See [operational audit and safe ownership](RELIABILITY.md) for how to preserve state after interruption, inconsistency or a foreign staging object.

## Prepare the offline assets

On a macOS arm64 build host with CPython 3.11, populate the pinned application build cache. Build from the intended verified Git commit into a new output directory:

```sh
python3.11 scripts/build-release.py "$VERIFIED_COMMIT" dist/private-release --with-wheelhouse
```

The application wheel and source archive are built from the nominated Git tree. Dependency preparation may use the public package index and the upstream parser distribution endpoint before isolation. It checks hashes from `requirements.lock` and retains the downloaded third-party wheels, including embedded notices. The experimental parser's locked sdist supplies its own hash-verified, platform-specific wheel through its build backend. The Python application and wheelhouse use no online service when installed or run from those prepared artifacts.

Provision a compatible PostgreSQL 17 server and command-line tools before disconnecting. The verified offline target has macOS 27.2.1 arm64, CPython 3.11.14 and PostgreSQL 17.6. An operator can prepare the approved PostgreSQL distribution and its linked runtime libraries through their OS packaging procedure, then verify that `initdb --version`, `pg_ctl --version` and `psql --version` report the intended version and the commands are on PATH. The wheelhouse contains Python dependencies. The PostgreSQL server comes from that prior OS preparation.

## Verify the downloaded install

Use an authorized GitHub account or a transfer from the private release, then disconnect or apply a network policy that permits only the local Unix socket for the replay.

```sh
gh release download v0.1.0 --repo it0615/martreconcile \
  --pattern 'martreconcile-0.1.0-py3-none-any.whl' \
  --pattern 'martreconcile-0.1.0-source.tar.gz' \
  --pattern 'martreconcile-0.1.0-deps-macos-arm64-cp311.tar.gz' \
  --pattern 'SHA256SUMS'
shasum -a 256 -c SHA256SUMS
tar -xzf martreconcile-0.1.0-deps-macos-arm64-cp311.tar.gz
tar -xzf martreconcile-0.1.0-source.tar.gz
(cd martreconcile-deps && shasum -a 256 -c SHA256SUMS)
python3.11 -m venv .venv
.venv/bin/python -m pip --isolated install --no-index --no-deps \
  martreconcile-deps/*.whl martreconcile-0.1.0-py3-none-any.whl
.venv/bin/python -m pip --isolated check
.venv/bin/python -I -m martreconcile --version
.venv/bin/python -I -m martreconcile check-dbt
.venv/bin/python -I martreconcile-0.1.0/examples/replay.py --verify-recovery
```

The dependency archive contains the platform metadata, locked dependency manifest and their asset hashes. The command should report package 0.1.0, dbt-core 1.12.8 and adapter 1.11.0. Check that December 1 goes from 10 to 16 units, the moved and cancelled days disappear, exact replay stays at sequence 2, the conflict is rejected, and unrelated sentinel data is preserved. The recovery run pauses a task-owned process after real dbt writes its private stage, confirms the visible boundary is still 1 with sequence 2 accepted, kills only that child, and independently verifies the new result after resume. The disposable PostgreSQL cluster is removed by the runner. See the [independent release gates](evaluation/RELEASE.md).
