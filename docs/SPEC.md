# Product specification

A data engineer operates a local PostgreSQL and dbt mart of daily units and active business keys. Source delivery batches are ordered operational records. A business event's date describes the day being aggregated. A revision identifies a corrected version of that business key. These are independent when an older business date receives a new revision.

## Expected daily rows

Start with a key on December 1 for 10 units and a second key on December 3 for 8 units. A third key arrives later, with a December 1 event day and 6 units. A correction moves the December 3 key to December 2 with the same eight units. A later cancellation makes that key inactive. A missing day has no row in the mart.

| Step | Day | Units | Active keys |
|---|---|---:|---:|
| Initial | 2026-12-01 | 10 | 1 |
| Initial | 2026-12-03 | 8 | 1 |
| Late arrival | 2026-12-01 | 16 | 2 |
| Late arrival | 2026-12-03 | 8 | 1 |
| Correction moves last key | 2026-12-02 | 8 | 1 |
| Correction moves last key | 2026-12-03 | absent | absent |
| Cancellation removes last key | 2026-12-01 | 16 | 2 |
| Cancellation removes last key | 2026-12-02 | absent | absent |

Independent reconciliation computes the whole expected day-to-aggregate mapping from accepted revisions independently of the dbt incremental selection. Compare the actual day keys and each count and quantity. Unique and non-null checks are useful schema constraints. A mart can satisfy both and still miss a legitimate historical revision or keep a stale aggregate.

## Scope

Use a trusted local PostgreSQL instance and an owned task schema, a fixed dbt project and authored fixtures. The proof concerns published PostgreSQL rows and recorded local processing. Customer databases, arbitrary user SQL or macros, cloud infrastructure, distributed streaming, GPU and service guarantees remain outside the project scope.

The [Phase 01 market and alternatives](phases/phase-01.md) connect the task to data modeling and quality work and describe what existing tools already support.

## Version 1 batch input

The CLI reads one UTF-8 JSON object from a local regular file of up to 4 MiB. It has exactly the fields `schema`, `batch_id` and `events`. The schema must be integer 1, and each batch contains 1–10,000 events. Batch IDs and business keys use ASCII letters, digits, underscores and hyphens, start with a letter or digit and contain 1–80 characters.

| Field | Rule |
|---|---|
| `event_key` | Business identity under the same ASCII rule as the batch ID |
| `revision` | Integer 1 through 2,147,483,647, inclusive |
| `operation` | `upsert` or `delete` |
| `event_day` | Required only for upsert. An actual calendar date in YYYY-MM-DD from year 0001 through 9999 |
| `units` | Required only for upsert. Integer from 0 through 1,000,000,000 |

Duplicate JSON field names, unknown fields, invalid UTF-8, fractional numbers and booleans are invalid. A delete contains the key, revision and operation; it has no day or quantity. Daily counts use bigint and aggregate units use exact PostgreSQL numeric arithmetic. The quantity bound times any bigint active-key count fits a 38-digit numeric aggregate.

The batch fingerprint is SHA-256 of canonical compact UTF-8 JSON with sorted object keys. Sort event objects by business key and revision with deterministic canonical-body order for tied keys. Delivery list order and formatting are immaterial. Duplicate identical rows contribute their multiplicity to the batch fingerprint, while the immutable event history retains one copy of that key/revision. Equivalent raw text encodings of the same accepted strings give the same fingerprint.

## Revision and replay rules

The greatest accepted revision determines the business key by operation. A lower late revision is retained in history and does not supersede the active value. An exact repeat of an existing key/revision is a duplicate. A different body for the same key/revision fails the entire incoming batch. That rule applies to earlier accepted revisions and conflicting records inside the same batch. The same batch ID and matching fingerprint return the same acceptance identity. The same ID with a changed fingerprint gives `batch_conflict`.

| Input for X | Visible day after processing | Units | Active keys |
|---|---|---:|---:|
| X v1 upsert | 2026-12-01 | 10 | 1 |
| X v3 date move | 2026-12-03 | 8 | 1 |
| X v2 delayed upsert | 2026-12-03 | 8 | 1 |
| X v4 delete | absent | absent | absent |
| X v5 zero-quantity upsert | 2026-12-01 | 0 | 1 |

After the move, December 1 is absent for this single-key example. A different v2 body in a later batch rejects that entire batch, even when another row in it would be valid. A genuine zero still represents one active key.

## Operator commands and read boundaries

The CLI connects to a local PostgreSQL Unix socket using explicit connection and owned schema settings. It emits structured JSON on success or stderr for errors. It accepts only the fixed model and data contract.

| Command | Observation |
|---|---|
| `init` | Provision the owned schema and its fixed table contract. |
| `ingest FILE` | Return a batch fingerprint, sequence and acceptance/replay state. The published mart is unchanged. |
| `resume` | Process accepted batches in order and atomically publish each completed mart boundary. |
| `status` | Report accepted and published boundaries and pending work. |
| `mart` | Read actual published PostgreSQL daily rows with the published boundary. |
| `audit [--limit N]` | Read bounded batch and dbt attempt metadata in one published snapshot. |
| `reconcile` | Compare those rows against a separately implemented full replay of immutable events at that same published boundary. For each wrong day, report the last batch boundary its actual value matches. |

| State | Meaning after interruption |
|---|---|
| Accepted | The whole source batch is durable, with its monotonic sequence. A process can resume at the next unpublished sequence. |
| Published | The actual mart and its progress moved together in one PostgreSQL commit. A lost response is discovered by reading this boundary. |
| Verified | An independent calculation compared the published mart and immutable event history at one consistent boundary. |

The comparison names every affected day with `missing`, `extra` or `different` status. A later accepted batch remains pending and is outside the oracle snapshot of the currently published state. Basic uniqueness and non-null checks are useful and do not replace this comparison.

Each entry in `boundary_matches` covers one wrong day. The actual value equals the true value just before batch `before_sequence` (`before_batch_id`), at the latest such boundary. `changes` counts the keys that batch `added`, `moved_in`, `moved_out`, `corrected` or `cancelled` on that day. `older_than_latest_day` marks a day before the newest day in the mart at that point, which a date watermark skips. Business keys are not reported.

A match is consistent with that batch being unapplied; an outside edit can look the same. For example, deleting a correct row matches the boundary before the day's first batch. A null `before_sequence` means the value matches no batch boundary. A skipped batch followed by an applied one can cause that, and so can an edit.

Stable error codes include `invalid_input`, `revision_conflict`, `batch_conflict`, `connection_failed`, `busy`, `dbt_failed`, `invalid_state` and `reconciliation_failed`. Default diagnostics contain logical state, stable codes and permitted row-level differences. Input body text, credentials, DSNs and personal paths are excluded. Runtime and throughput claims require the Phase 08 measurement.
