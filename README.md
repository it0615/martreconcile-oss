# MartReconcile

MartReconcile is an on-premises dbt and PostgreSQL reconciliation tool for a daily quantity and active-key mart. The operator receives batches containing new events, late arrivals, date-moving corrections and cancellations. It checks the resulting dates and aggregate values against an independent recomputation from accepted source revisions.

A model that filters new rows by the latest date already in the mart can miss a revision that arrives later for an earlier day. An aggregate can also keep a stale row after its last active event moves to another date or is cancelled. Comparing the actual mart with an independent full calculation tests both values and row absence.

The initial scope is one trusted PostgreSQL instance with an owned schema, the project's fixed dbt models and authored inputs. See the [product specification](docs/SPEC.md), [market research](docs/phases/phase-01.md), [roadmap](docs/ROADMAP.md) and [verification progress](docs/PROGRESS.md).
