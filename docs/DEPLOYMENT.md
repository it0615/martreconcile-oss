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

Cache preparation may access the package index. CI installs into a fresh venv from its build and cache with network access disabled, then verifies the actual bundled dbt project parser and adapter. The container build needs the base image and pinned wheel dependencies. Runtime installation and container execution use no network. Container checks run under UID 65534 with a read-only root and a private tmpfs. dbt uses a private container IPC namespace for its adapter semaphore. Parse accesses no database.

## PostgreSQL publication scope

Set explicit `--socket`, `--port`, `--database`, `--user` and `--schema` before subcommands. The socket directory and socket must be owned by the current OS user, and the directory must be private. Schema names begin with `mr_` and contain 1–20 subsequent lowercase ASCII letters, digits or underscores. Use a task-owned database or namespace. The PostgreSQL role needs permission to create its managed schema and private working schemas. A pre-existing schema without the current owner's product marker is rejected.

Use `init` once for the owned schema. Ingest a local batch with `ingest FILE`, then run `resume`. Actual installed dbt runs the fixed affected-day and daily replacement models through a bounded child with PostgreSQL statement and lock timeouts. The application checks the tentative whole mart against independent full truth before committing daily rows and progress together. Read `status`, `mart` and `reconcile` for the accepted/published boundary, observed rows and independent exact comparison. A later resume processes only sequences beyond the durable published marker.

## Inspect the workflow

For the shortest isolated demonstration, install the package and run `python -I examples/replay.py` from the source tree. It owns the temporary server, validates authored batches in [the source examples](../examples/fixtures), reads the mart from a separate connection and stops its completed cluster. It needs PostgreSQL 17 binaries on PATH and the installed package's dbt adapter. The test role is generated for its own private socket.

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
