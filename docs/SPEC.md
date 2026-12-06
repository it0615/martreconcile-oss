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
