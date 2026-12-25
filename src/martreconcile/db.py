"""Own PostgreSQL acceptance, private dbt work and atomic mart publication."""

import json
import os
import re
import stat
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Self
from uuid import uuid4

import psycopg2  # type: ignore[import-untyped]
from psycopg2 import sql

from .dbt_runtime import invoke_dbt
from .engine import Batch, Event, new_revisions
from .errors import MartError
from .oracle import Daily, Difference, compare, match_boundaries, rebuild

NAME = re.compile(r"[a-z_][a-z0-9_]{0,39}")
SCHEMA = re.compile(r"mr_[a-z0-9_]{1,20}")
MODELS = ("model.martreconcile.affected_days", "model.martreconcile.daily_stage")
MANAGED_TABLES = {
    "marker",
    "batches",
    "accepted_history",
    "progress",
    "daily_mart",
    "run_attempts",
}
STAGE_MARKER = "martreconcile_stage_owner"
STAGE_TABLES = {
    STAGE_MARKER,
    *(
        model + suffix
        for model in ("affected_days", "daily_stage")
        for suffix in ("", "__dbt_tmp", "__dbt_backup")
    ),
}
DDL = """
CREATE TABLE marker (version int NOT NULL PRIMARY KEY CHECK (version = 1));
INSERT INTO marker VALUES (1);
CREATE TABLE batches (
    sequence bigint PRIMARY KEY CHECK (sequence > 0),
    batch_id text NOT NULL UNIQUE,
    fingerprint text NOT NULL CHECK (length(fingerprint) = 64),
    input_count integer NOT NULL CHECK (input_count BETWEEN 1 AND 10000),
    new_count integer NOT NULL CHECK (new_count BETWEEN 0 AND input_count)
);
CREATE TABLE accepted_history (
    event_key text NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    operation text NOT NULL CHECK (operation IN ('upsert', 'delete')),
    event_day date,
    units integer,
    accepted_sequence bigint NOT NULL REFERENCES batches(sequence),
    PRIMARY KEY (event_key, revision),
    CHECK (
        (operation = 'upsert' AND event_day IS NOT NULL AND units IS NOT NULL
         AND units BETWEEN 0 AND 1000000000)
        OR (operation = 'delete' AND event_day IS NULL AND units IS NULL)
    )
);
CREATE INDEX history_boundary ON accepted_history (accepted_sequence);
CREATE TABLE progress (
    singleton boolean PRIMARY KEY CHECK (singleton),
    published_sequence bigint NOT NULL CHECK (published_sequence >= 0)
);
INSERT INTO progress VALUES (true, 0);
CREATE TABLE daily_mart (
    event_day date PRIMARY KEY,
    units numeric(38, 0) NOT NULL CHECK (units >= 0),
    active_keys bigint NOT NULL CHECK (active_keys > 0)
);
CREATE TABLE run_attempts (
    stage_schema text PRIMARY KEY,
    sequence bigint NOT NULL REFERENCES batches(sequence),
    state text NOT NULL CHECK (state IN ('staged', 'interrupted', 'published', 'failed')),
    started_at timestamptz NOT NULL DEFAULT current_timestamp,
    finished_at timestamptz
);
"""


@dataclass(frozen=True)
class Config:
    socket: Path
    port: int
    database: str
    user: str
    schema: str

    def validate(self) -> None:
        if (
            not self.socket.is_absolute()
            or not 1 <= self.port <= 65535
            or not NAME.fullmatch(self.database)
            or not NAME.fullmatch(self.user)
            or not SCHEMA.fullmatch(self.schema)
            or any(
                name in os.environ
                for name in (
                    "PGHOSTADDR",
                    "PGSERVICE",
                    "PGSERVICEFILE",
                    "PGPASSFILE",
                    "PGPASSWORD",
                )
            )
        ):
            raise MartError("invalid_input")
        try:
            directory = self.socket.lstat()
            endpoint = (self.socket / f".s.PGSQL.{self.port}").lstat()
        except (OSError, ValueError):
            raise MartError("connection_failed") from None
        if (
            not stat.S_ISDIR(directory.st_mode)
            or directory.st_uid != os.getuid()
            or directory.st_mode & 0o077
            or not stat.S_ISSOCK(endpoint.st_mode)
            or endpoint.st_uid != os.getuid()
        ):
            raise MartError("invalid_input")

    def dbt_profile(self, schema: str) -> dict[str, object]:
        return {
            "type": "postgres",
            "host": str(self.socket),
            "port": self.port,
            "dbname": self.database,
            "user": self.user,
            "password": "",
            "schema": schema,
            "threads": 1,
            "connect_timeout": 5,
        }


@contextmanager
def _guard() -> Iterator[None]:
    try:
        yield
    except psycopg2.Error as failure:
        if failure.pgcode in {"55P03", "57014", "40P01", "40001"}:
            raise MartError("busy") from None
        if isinstance(failure, psycopg2.OperationalError):
            raise MartError("connection_failed") from None
        raise MartError("invalid_state") from None


class Store:
    def __init__(self, config: Config) -> None:
        config.validate()
        self.config = config
        self.connection: Any
        with _guard():
            with TemporaryDirectory(prefix="mart-local-auth-") as temporary:
                empty_passfile = Path(temporary) / "pgpass"
                empty_passfile.touch(mode=0o600)
                self.connection = psycopg2.connect(
                    host=str(config.socket),
                    port=config.port,
                    dbname=config.database,
                    user=config.user,
                    password="",
                    passfile=str(empty_passfile),
                    connect_timeout=5,
                    sslmode="disable",
                    options="-c statement_timeout=60000 -c lock_timeout=5000",
                )
            try:
                with self.connection, self.connection.cursor() as cursor:
                    cursor.execute(
                        sql.SQL("SET search_path TO {}").format(
                            sql.Identifier(config.schema)
                        )
                    )
            except BaseException:
                self.connection.close()
                raise

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.connection.close()

    @contextmanager
    def _writer(self) -> Iterator[None]:
        lock = f"martreconcile:{self.config.database}:{self.config.schema}"
        with _guard(), self.connection, self.connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", (lock,)
            )
            if not cursor.fetchone()[0]:
                raise MartError("busy")
        try:
            yield
        finally:
            with _guard(), self.connection, self.connection.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_advisory_unlock(hashtextextended(%s, 0))", (lock,)
                )

    def _checkpoint(self, name: str) -> None:
        """Integration children override the method at known persistent boundaries."""

    def _managed(self, cursor: Any) -> None:
        cursor.execute(
            "SELECT nspowner = (SELECT oid FROM pg_roles WHERE rolname = current_user) "
            "FROM pg_namespace WHERE nspname = %s",
            (self.config.schema,),
        )
        owner = cursor.fetchone()
        if owner is None or not owner[0]:
            raise MartError("invalid_state")
        cursor.execute(
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON c.relnamespace = n.oid "
            "WHERE n.nspname = %s AND c.relkind = 'r' "
            "AND c.relowner = n.nspowner AND c.relname = ANY(%s)",
            (self.config.schema, sorted(MANAGED_TABLES)),
        )
        if {name for (name,) in cursor.fetchall()} != MANAGED_TABLES:
            raise MartError("invalid_state")
        cursor.execute("SELECT version FROM marker")
        if cursor.fetchall() != [(1,)]:
            raise MartError("invalid_state")

    def init(self) -> dict[str, object]:
        with (
            self._writer(),
            _guard(),
            self.connection,
            self.connection.cursor() as cursor,
        ):
            cursor.execute(
                "SELECT 1 FROM pg_namespace WHERE nspname = %s", (self.config.schema,)
            )
            if cursor.fetchone() is None:
                cursor.execute(
                    sql.SQL("CREATE SCHEMA {}").format(
                        sql.Identifier(self.config.schema)
                    )
                )
                cursor.execute(DDL)
            self._managed(cursor)
            return {"status": "ready", "schema": self.config.schema}

    def _boundaries(self, cursor: Any) -> tuple[int, int]:
        cursor.execute(
            "SELECT coalesce((SELECT max(sequence) FROM batches), 0), published_sequence "
            "FROM progress WHERE singleton"
        )
        row = cursor.fetchone()
        if row is None or row[1] > row[0]:
            raise MartError("invalid_state")
        return int(row[0]), int(row[1])

    def _known(self, cursor: Any, incoming: tuple[Event, ...]) -> tuple[Event, ...]:
        cursor.execute(
            "SELECT h.event_key, h.revision, h.operation, h.event_day, h.units "
            "FROM accepted_history h JOIN "
            "(SELECT DISTINCT * FROM unnest(%s::text[], %s::integer[])) AS wanted(event_key, revision) "
            "USING(event_key, revision)",
            ([row.key for row in incoming], [row.revision for row in incoming]),
        )
        return tuple(Event(*row) for row in cursor.fetchall())

    def ingest(self, batch: Batch) -> dict[str, object]:
        with self._writer(), _guard():
            with self.connection, self.connection.cursor() as cursor:
                self._managed(cursor)
                cursor.execute(
                    "SELECT sequence, fingerprint, input_count, new_count FROM batches WHERE batch_id = %s",
                    (batch.batch_id,),
                )
                known = cursor.fetchone()
                if known is not None:
                    if known[1] != batch.fingerprint:
                        raise MartError("batch_conflict")
                    return {
                        "status": "replay",
                        "batch_id": batch.batch_id,
                        "sequence": known[0],
                        "fingerprint": known[1],
                        "input_count": known[2],
                        "new_count": known[3],
                    }
                revisions = new_revisions(
                    batch.events, self._known(cursor, batch.events)
                )
                accepted, _ = self._boundaries(cursor)
                sequence = accepted + 1
                cursor.execute(
                    "INSERT INTO batches VALUES (%s, %s, %s, %s, %s)",
                    (
                        sequence,
                        batch.batch_id,
                        batch.fingerprint,
                        len(batch.events),
                        len(revisions),
                    ),
                )
                cursor.executemany(
                    "INSERT INTO accepted_history VALUES (%s, %s, %s, %s, %s, %s)",
                    [
                        (
                            row.key,
                            row.revision,
                            row.operation,
                            row.day,
                            row.units,
                            sequence,
                        )
                        for row in revisions
                    ],
                )
            self._checkpoint("after_acceptance")
            return {
                "status": "accepted",
                "batch_id": batch.batch_id,
                "sequence": sequence,
                "fingerprint": batch.fingerprint,
                "input_count": len(batch.events),
                "new_count": len(revisions),
            }

    def _read_mart(self, cursor: Any) -> tuple[Daily, ...]:
        cursor.execute(
            "SELECT event_day, units, active_keys FROM daily_mart ORDER BY event_day"
        )
        return tuple(
            Daily(row[0], int(row[1]), int(row[2])) for row in cursor.fetchall()
        )

    def _truth(self, cursor: Any, sequence: int) -> tuple[Daily, ...]:
        cursor.execute(
            "SELECT event_key, revision, operation, event_day, units "
            "FROM accepted_history WHERE accepted_sequence <= %s",
            (sequence,),
        )
        return rebuild(Event(*row) for row in cursor)

    def _boundary_matches(
        self, cursor: Any, sequence: int, differences: tuple[Difference, ...]
    ) -> list[dict[str, object]]:
        if not differences:
            return []
        cursor.execute(
            "SELECT accepted_sequence, event_key, revision, operation, event_day, units "
            "FROM accepted_history WHERE accepted_sequence <= %s",
            (sequence,),
        )
        found = match_boundaries(
            ((row[0], Event(*row[1:])) for row in cursor), differences
        )
        cursor.execute(
            "SELECT sequence, batch_id FROM batches WHERE sequence = ANY(%s)",
            (
                [
                    match.before_sequence
                    for match in found
                    if match.before_sequence is not None
                ],
            ),
        )
        names = dict(cursor.fetchall())
        return [
            {**match.public(), "before_batch_id": names.get(match.before_sequence)}
            for match in found
        ]

    @contextmanager
    def _snapshot(self) -> Iterator[Any]:
        with _guard(), self.connection, self.connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            self._managed(cursor)
            yield cursor

    def status(self) -> dict[str, object]:
        with self._snapshot() as cursor:
            accepted, published = self._boundaries(cursor)
            return {
                "accepted_sequence": accepted,
                "published_sequence": published,
                "pending": accepted - published,
            }

    def mart(self) -> dict[str, object]:
        with self._snapshot() as cursor:
            _, sequence = self._boundaries(cursor)
            return {
                "published_sequence": sequence,
                "rows": [row.public() for row in self._read_mart(cursor)],
            }

    def reconcile(self, expected_sequence: int | None = None) -> dict[str, object]:
        with self._snapshot() as cursor:
            accepted, sequence = self._boundaries(cursor)
            if expected_sequence is not None and sequence != expected_sequence:
                raise MartError(
                    "boundary_mismatch",
                    expected_sequence=expected_sequence,
                    published_sequence=sequence,
                )
            actual = self._read_mart(cursor)
            expected = self._truth(cursor, sequence)
            differences = compare(expected, actual)
            return {
                "accepted_sequence": accepted,
                "published_sequence": sequence,
                "differences": [row.public() for row in differences],
                "boundary_matches": self._boundary_matches(
                    cursor, sequence, differences
                ),
                "actual_rows": len(actual),
                "expected_rows": len(expected),
            }

    def audit(self, limit: int) -> dict[str, object]:
        if not 1 <= limit <= 100:
            raise MartError("invalid_input")
        with self._snapshot() as cursor:
            accepted, published = self._boundaries(cursor)
            cursor.execute(
                "SELECT sequence, batch_id, fingerprint, input_count, new_count FROM batches "
                "ORDER BY sequence DESC LIMIT %s",
                (limit,),
            )
            batches = [
                {
                    "sequence": sequence,
                    "batch_id": identifier,
                    "fingerprint": fingerprint,
                    "input_count": incoming,
                    "new_count": novel,
                    "status": "published" if sequence <= published else "pending",
                }
                for sequence, identifier, fingerprint, incoming, novel in reversed(
                    cursor.fetchall()
                )
            ]
            cursor.execute(
                "SELECT sequence, state, started_at, finished_at FROM run_attempts "
                "ORDER BY started_at DESC, stage_schema DESC LIMIT %s",
                (limit,),
            )
            attempts = [
                {
                    "sequence": sequence,
                    "state": state,
                    "started_at": started.isoformat(),
                    "finished_at": finished.isoformat() if finished else None,
                }
                for sequence, state, started, finished in reversed(cursor.fetchall())
            ]
            return {
                "accepted_sequence": accepted,
                "published_sequence": published,
                "limit": limit,
                "batches": batches,
                "attempts": attempts,
            }

    def _drop_stage(self, cursor: Any, stage: str) -> None:
        if not re.fullmatch(re.escape(self.config.schema) + r"_w_[0-9a-f]{12}", stage):
            raise MartError("invalid_state")
        cursor.execute(
            "SELECT nspowner = (SELECT oid FROM pg_roles WHERE rolname = current_user) "
            "FROM pg_namespace WHERE nspname = %s",
            (stage,),
        )
        namespace = cursor.fetchone()
        if namespace is None:
            return
        if not namespace[0]:
            raise MartError("invalid_state")
        cursor.execute(
            "SELECT c.relname, c.relkind, c.relowner = n.nspowner "
            "FROM pg_class c JOIN pg_namespace n ON c.relnamespace = n.oid "
            "WHERE n.nspname = %s AND c.relkind NOT IN ('i', 'I', 't')",
            (stage,),
        )
        contents = cursor.fetchall()
        if not any(name == STAGE_MARKER for name, _, _ in contents) or any(
            name not in STAGE_TABLES or kind != "r" or not owned
            for name, kind, owned in contents
        ):
            raise MartError("invalid_state")
        cursor.execute(
            "SELECT sequence FROM run_attempts WHERE stage_schema = %s", (stage,)
        )
        attempt = cursor.fetchone()
        cursor.execute(
            sql.SQL("SELECT managed_schema, sequence FROM {}").format(
                sql.Identifier(stage, STAGE_MARKER)
            )
        )
        if attempt is None or cursor.fetchall() != [(self.config.schema, attempt[0])]:
            raise MartError("invalid_state")
        for name, _, _ in contents:
            cursor.execute(
                sql.SQL("DROP TABLE {} RESTRICT").format(sql.Identifier(stage, name))
            )
        cursor.execute(sql.SQL("DROP SCHEMA {} RESTRICT").format(sql.Identifier(stage)))

    def _clean_stale(self, cursor: Any) -> None:
        cursor.execute("SELECT stage_schema FROM run_attempts WHERE state = 'staged'")
        for (stage,) in cursor.fetchall():
            self._drop_stage(cursor, stage)
        cursor.execute(
            "UPDATE run_attempts SET state = 'interrupted', finished_at = clock_timestamp() "
            "WHERE state = 'staged'"
        )

    def _stage(self, sequence: int, stage: str) -> tuple[str, ...]:
        with TemporaryDirectory(prefix="mart-dbt-work-") as temporary:
            root = Path(temporary)
            try:
                invoke_dbt(
                    root,
                    self.config.dbt_profile(stage),
                    "run",
                    {"source_schema": self.config.schema, "batch_sequence": sequence},
                    models=("affected_days", "daily_stage"),
                )
                runs = json.loads(
                    (root / "target/run_results.json").read_text(encoding="utf-8")
                )
                successful = tuple(
                    sorted(
                        run["unique_id"]
                        for run in runs["results"]
                        if run["status"] == "success"
                    )
                )
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                subprocess.SubprocessError,
            ):
                raise MartError("dbt_failed") from None
            if successful != MODELS:
                raise MartError("dbt_failed")
            return successful

    def _publish(self, sequence: int, stage: str) -> list[str]:
        days = sql.Identifier(stage, "affected_days")
        staged = sql.Identifier(stage, "daily_stage")
        with self.connection, self.connection.cursor() as cursor:
            cursor.execute(
                sql.SQL(
                    "SELECT 1 FROM {} s WHERE NOT EXISTS "
                    "(SELECT 1 FROM {} d WHERE d.event_day = s.event_day) LIMIT 1"
                ).format(staged, days)
            )
            if cursor.fetchone() is not None:
                raise MartError("reconciliation_failed")
            cursor.execute(
                sql.SQL("SELECT event_day FROM {} ORDER BY event_day").format(days)
            )
            affected = [day.isoformat() for (day,) in cursor.fetchall()]
            cursor.execute(
                sql.SQL(
                    "DELETE FROM daily_mart WHERE event_day IN "
                    "(SELECT event_day FROM {})"
                ).format(days)
            )
            cursor.execute(
                sql.SQL(
                    "INSERT INTO daily_mart SELECT event_day, units, active_keys FROM {}"
                ).format(staged)
            )
            if compare(self._truth(cursor, sequence), self._read_mart(cursor)):
                raise MartError("reconciliation_failed")
            cursor.execute(
                "UPDATE progress SET published_sequence = %s "
                "WHERE singleton AND published_sequence = %s",
                (sequence, sequence - 1),
            )
            if cursor.rowcount != 1:
                raise MartError("invalid_state")
            self._drop_stage(cursor, stage)
            cursor.execute(
                "UPDATE run_attempts SET state = 'published', finished_at = clock_timestamp() "
                "WHERE stage_schema = %s",
                (stage,),
            )
            return affected

    def resume(self) -> dict[str, object]:
        applied = []
        with self._writer(), _guard():
            with self.connection, self.connection.cursor() as cursor:
                self._managed(cursor)
                self._clean_stale(cursor)
                accepted, published = self._boundaries(cursor)
            for sequence in range(published + 1, accepted + 1):
                stage = f"{self.config.schema}_w_{uuid4().hex[:12]}"
                with self.connection, self.connection.cursor() as cursor:
                    cursor.execute(
                        sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(stage))
                    )
                    marker = sql.Identifier(stage, STAGE_MARKER)
                    cursor.execute(
                        sql.SQL(
                            "CREATE TABLE {} (managed_schema text NOT NULL, sequence bigint NOT NULL)"
                        ).format(marker)
                    )
                    cursor.execute(
                        sql.SQL("INSERT INTO {} VALUES (%s, %s)").format(marker),
                        (self.config.schema, sequence),
                    )
                    cursor.execute(
                        "INSERT INTO run_attempts (stage_schema, sequence, state) VALUES (%s, %s, 'staged')",
                        (stage, sequence),
                    )
                try:
                    models = self._stage(sequence, stage)
                    self._checkpoint("before_publication")
                    changed = self._publish(sequence, stage)
                except MartError:
                    with self.connection, self.connection.cursor() as cursor:
                        self._drop_stage(cursor, stage)
                        cursor.execute(
                            "UPDATE run_attempts SET state = 'failed', finished_at = clock_timestamp() "
                            "WHERE stage_schema = %s",
                            (stage,),
                        )
                    raise
                self._checkpoint("after_publication")
                applied.append(
                    {
                        "sequence": sequence,
                        "affected_days": len(changed),
                        "dates": changed,
                        "models": list(models),
                    }
                )
            return {
                "accepted_sequence": accepted,
                "published_sequence": accepted,
                "applied": applied,
            }
