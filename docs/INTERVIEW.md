# MartReconcile interview guide

## One-minute explanation

MartReconcile handles late corrections in a local daily dbt and PostgreSQL mart. A batch has an immutable identity and each business key can carry increasing revisions. The fixed dbt models identify old and new affected dates, then calculate their active-key count and quantity. The application processes an independent full history replay before committing the visible mart and its published sequence together. The actual demo corrects a prior day from 10 to 16 and removes groups left empty by movement or cancellation. Its release rehearsal stops a real child after staging and checks the resumed result with a separate SQL reader.

## Five-minute walkthrough

1. **Problem, 0:00–0:45.** Use the 10→16 case. A newer arrival can target an earlier business date. A unique, non-null day can still carry an incorrect total.
2. **Model and intent, 0:45–1:45.** Draw accepted batches, immutable revisions, dbt stage, visible mart and progress. Explain a stale lower revision, exact replay and same-revision body conflict.
3. **Publication and failure, 1:45–2:55.** Walk through the private stage, previous and next days, SQL replacement and full replay rollback guard. Explain database sessions and the atomic consumer boundary.
4. **Observed results, 2:55–4:10.** Show the independent direct SQL result, actual crash recovery and 7/7 candidate/full vs 1/7 watermark semantic outcomes. Explain why one versus sixteen rewrites does not establish speed-up.
5. **Deployment and scope, 4:10–5:00.** Show the offline wheelhouse, private Unix-socket PostgreSQL and explicit operator recovery. Describe the local trust boundary and the independent AI review roles. [Release verification](evaluation/RELEASE.md)

## Questions

**Why compare latest business revision rather than arrival sequence?** Delivery order can differ from the business correction order. Accepted sequence defines the published snapshot. Revision defines the currently active representation of a key within it.

**Why can a profitable small data optimization miss updates?** Filtering greater than the current maximum day excludes older days by construction. Group shape and uniqueness can remain valid while its stored values and key set disagree with history.

**What happens after dbt writes its stage and the app stops?** Readers still see the previous published rows and sequence. Resume restages the earliest pending sequence, verifies it and commits one visible result.

**How is the oracle independent?** It reads every immutable revision in the same snapshot and derives latest state and grouped truth in Python. It consumes no candidate affected-date list or dbt results as truth.

**Did the candidate run faster?** Sparse fewer rewrites and exact output were measured. The full rebuild had a slightly lower median in the offered environment. Startup and child processing dominated parent CPU; the attempted two-thread improvement did not pass.

**Who did the work?** The user directed scope and evidence requirements. AI agents authored and checked the implementation. A separate AI reviewer repeated the acceptance checks. [Contribution record](PORTFOLIO.md#contribution-record)

## Reading order

| Read | Follow | Verify |
|---|---|---|
| [engine.py](../src/martreconcile/engine.py), `normalize`, `new_revisions` | Strict type and immutable conflict rules, canonical identity | [Core fixtures](../tests/unit/test_engine.py) |
| [affected_days.sql](../src/martreconcile/dbt_project/models/affected_days.sql) and [daily_stage.sql](../src/martreconcile/dbt_project/models/daily_stage.sql) | Old/new changes, active groups and absent replacements | [Real PostgreSQL cases](../tests/integration/test_postgres.py) |
| [db.py](../src/martreconcile/db.py), `ingest`, `resume`, `_publish` | Writer lock, pending acceptance, private stage and same-commit progress | [Real subprocess recovery](../tests/integration/test_postgres.py) |
| [oracle.py](../src/martreconcile/oracle.py), `rebuild`, `compare` | Recompute expected dates independently and classify each difference | [Independent oracle checks](../tests/unit/test_engine.py) |
| [evaluate.py](../benchmarks/evaluate.py) and [summarize.py](../benchmarks/summarize.py) | Execute actual baseline SQL, collect raw row-level and timing evidence | [Raw observations](../benchmarks/results/local-postgres.json) |
