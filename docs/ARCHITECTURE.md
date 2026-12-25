# Architecture

A local CLI validates strict batch JSON and an explicit owned PostgreSQL schema. It accepts immutable events and tracks a separate published boundary. The installed package includes a fixed dbt project. The database and dbt commands use separate PostgreSQL sessions.

```mermaid
flowchart LR
  J[Batch file] --> V[Strict validation]
  V --> B[Accepted batches and immutable events]
  B --> D[Fixed dbt staged calculation]
  D --> W[Private stage of affected dates and daily rows]
  W --> P[Atomic PostgreSQL publication]
  P --> M[Daily mart and published sequence]
  B --> O[Independent full event replay]
  M --> O
  O --> C[Missing extra and different days]
```

## Sources and publication

| Relation | Role and key |
|---|---|
| `batches` | Unique logical batch ID and contiguous acceptance sequence, canonical fingerprint and row metadata |
| `accepted_history` | One immutable accepted revision per business key and revision, with the first accepting sequence |
| `progress` | Singleton row holding the published sequence |
| `daily_mart` | Published PostgreSQL mart keyed by business date, with nonnegative units and positive active-key count |
| `run_attempts` | Working schema and attempt association with status for the owning run |
| Staging relations | Attempt-specific private staging copies computed by the fixed dbt models |

One task-owned schema has one writer's session-level advisory lock. Ingest obtains it before checking replays and conflicts. Accepted events and their batch metadata commit together. Different state schemas have independent lock namespaces. Invalid and conflicting batches roll back without adding a sequence.

Resume processes the first accepted batch beyond the published sequence. For keys with newly accepted revisions, dbt computes latest states at the previous and target boundaries. The applicable higher revision determines whether a key stays, moves, appears or disappears. Both the earlier active day and later active day enter the private affected-day set for a real state change. A delayed lower revision and an equal repeat do not change the selected revision. The fixed dbt models calculate all active keys at the target boundary, then recalculate totals for affected days only. They emit the affected-day set separately from replacement rows. An affected day with no remaining keys has no replacement row.

The orchestrator reads dbt's stage relations, checks they belong to the attempt and publishable sequence, then replaces affected rows in a guarded PostgreSQL transaction. Removed days are deleted. Remaining daily rows are inserted from the stage. Before advancing progress, an independent full replay verifies the tentative complete mart at the target sequence. A mismatch rolls the publication back. Progress advances in the same transaction. The independent check reports a published boundary's actual dates and values. A dbt process exit status alone supports no claim about publication or verified correctness.

## Process interruption

| Boundary | Durable consumer view | Retry |
|---|---|---|
| Before acceptance commit | Prior sequence and prior mart | Resubmit the same batch ID. |
| After acceptance before staged calculation | Accepted batch and the unchanged published mart | Resume starts at the first pending sequence. |
| After dbt stage before publication | Prior published mart and progress plus an unpublished private attempt | Resume rebuilds in a new owned attempt namespace. A stale stage cannot publish through a later attempt. |
| After publication before response | Updated rows and published sequence from one PostgreSQL commit | Resume observes an already published sequence and skips it. |

Run dbt with the package's fixed project, explicit local Unix-socket profile, a fresh private working directory and a per-attempt staging schema. The invoking process holds the writer lock while dbt uses separate connections. If the process dies, its lock releases. A dbt child can only finish its own unpublished stage. A future attempt uses a different token and can remove only recognized stale staging it owns. Other database relations remain untouched. A bounded lock wait or statement timeout yields a stable error.

## Independent comparison and trust

A reconciliation request reads the published sequence, `daily_mart` and accepted events up to that sequence in one `REPEATABLE READ` read-only transaction. It builds the latest state for every business key from immutable evidence in independent code. The reference never reads candidate affected dates, candidate latest-key state or the dbt SQL as an answer. It reports missing, extra and different days separately.

The packaged dbt project also defines tests for null, duplicate and out-of-range values, and for replacement rows outside the affected days. They run in CI, not during `resume`, because the replay above is the stricter gate. A date-watermark mart that misses a late event [passes all of them](../tests/integration/test_dbt_models.py) and fails reconciliation.

Run on a trusted local PostgreSQL instance with a dedicated database or authorized owned namespace. Use bound SQL parameters for values and fixed or strictly validated schema identifiers. A Unix socket owned by the local operator is required. The application saves no arbitrary user SQL, macros, connection strings or credentials in source or diagnostic evidence. PostgreSQL process startup, configuration of unrelated database services, external connectivity, scheduling, clusters and distributed SLA are outside the supported application boundary.

See [staged publication](adr/0001-staged-dbt-publish.md), [independent oracle](adr/0002-independent-oracle.md) and [deployment assumptions](DEPLOYMENT.md).
