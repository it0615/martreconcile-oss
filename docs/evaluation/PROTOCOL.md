# Frozen PostgreSQL and dbt protocol

Run the candidate from the verified Phase 07 product code and the Phase 08 fixed comparison models. Use three distinct source and destination schema pairs for each scenario, with a separate disposable PostgreSQL cluster on a private Unix socket. Each execution uses identical immutable accepted events for each prefix. The independent oracle reads the original accepted event rows and rebuilds the full daily mapping. It does not read either dbt baseline as the answer.

## Workloads

- The semantic run begins with 10 units on 2026-12-01 and 8 on 2026-12-03, then adds a late 6 to December 1. Continue with same-day correction, moving the last key, cancellation, an older out-of-order revision, a zero-unit resurrection, identical batch replay and a conflicting batch with an otherwise valid row. Run once per route. Retain accepted and rejected/replayed attempts separately.
- The timed sparse workload starts with 80 business keys across 16 days, then adds one older-day event. The dense workload starts with 800 keys across 40 days and then moves revisions for its first 80 events plus one older-day event. Use CPython `random.Random(46168 + count)` and draw integers 0–1,000 for initial units, deterministic date spacing and names; record input fingerprint per batch. Each route and size has three measured late batches across new schemas. The successfully published initial seed warms the route for each measured pair. Run sparse before dense and rotate profiles within each size by repetition. Record warmups separately.
- Inject one missing, extra and different day into separate copies of a known-input oracle output. Count these controls separately from actual PostgreSQL results.

## Routes and measured boundaries

| Route | Actual implementation |
|---|---|
| Date watermark | dbt PostgreSQL incremental `delete+insert`, unique event day. Filter a delta view with `event_day >= max(previous target event day)`, including a full initial run. Observe the delta day keys directly. |
| Full | Actual dbt table rebuild using every applicable historical revision at each accepted boundary. Count the built relation's replacement rows. |
| Candidate | The installed product's fixed affected-day and replacement models, private staging, complete independent precommit verification and atomic publication. Inspect the returned affected-day keys. |

Time the dbt operation and publication where applicable from the in-process route invocation until return. Time raw acceptance separately. Compare successful requests for latency and both successes and failed attempts for rate denominators when elapsed times are known. p95 uses nearest rank and can be the largest of three measurements. Record parent/orchestrator and waited-child CPU time within each timed operation. Parent-observed process lifetime peak RSS is cumulative and distinct from per-attempt CPU; it excludes the long-running PostgreSQL server and should not be read as machine-wide memory. Record OS, CPU/RAM, PostgreSQL, dbt/adapter, Python and local temporary volume. File caches start warm after initial iterations; the runner does not purge them.

As a single tuning hypothesis compare dbt thread defaults 1 and 2 using the same candidate operations and three timed dense repetitions. Actual private stage models depend on each other. The trial is benchmark-only. Retain default unless the trial improves the candidate dense median by at least 20% and does not regress p95, with identical correctness. P08 makes no production load or distributed SLA claim.
