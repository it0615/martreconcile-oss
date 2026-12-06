# MartReconcile

MartReconcile is an on-premises dbt and PostgreSQL reconciliation tool for a daily quantity and active-key mart. The operator receives batches containing new events, late arrivals, date-moving corrections and cancellations. It checks the resulting dates and aggregate values against an independent recomputation from accepted source revisions.

A model that filters new rows by the latest date already in the mart can miss a revision that arrives later for an earlier day. An aggregate can also keep a stale row after its last active event moves to another date or is cancelled. Comparing the actual mart with an independent full calculation tests both values and row absence.

The initial scope is one trusted PostgreSQL instance with an owned schema, the project's fixed dbt models and authored inputs. See the [product specification](docs/SPEC.md), [market research](docs/phases/phase-01.md), [roadmap](docs/ROADMAP.md) and [verification progress](docs/PROGRESS.md).

## Quick start

Install the wheel and pinned adapter dependencies using the [offline release installation guide](docs/DEPLOYMENT.md#verify-the-downloaded-install). With PostgreSQL 17 `initdb` and `pg_ctl` on PATH, run the following from a source checkout or expanded source archive using the installed environment's interpreter.

```sh
python -I examples/replay.py
```

The script starts and stops its own PostgreSQL cluster with a private Unix socket and no TCP listener. It sends the authored [batches](examples/fixtures) through the installed CLI, runs the real dbt models, reads actual rows over a separate PostgreSQL connection and verifies the published boundary. The late arrival changes December 1 from 10 to 16 units. Later movement and cancellation remove dates with no active keys. An exact replay preserves the existing sequence, and a conflicting revision is rejected in full. See [manual commands and recovery](docs/DEPLOYMENT.md#inspect-the-workflow).

See [verified publication and crash replay](docs/DEPLOYMENT.md#verify-the-downloaded-install) for the archived package, pinned dependencies and an actual SIGKILL recovery. [Benchmark results](docs/evaluation/RESULTS.md) · [Release gates](docs/evaluation/RELEASE.md) · [Portfolio](docs/PORTFOLIO.md) · [Interview guide](docs/INTERVIEW.md)
