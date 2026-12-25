# Actual PostgreSQL and dbt results

The measured build was `c464ec36b36b7f889cce93afe2d9ffe6899f06ab` with PostgreSQL 17.6, dbt-core 1.12.8, dbt-postgres 1.11.0 and Python 3.13.5 on macOS 27.2.1 arm64, an Apple M5 Pro with 64 GiB RAM and local APFS. The real benchmark used one disposable PostgreSQL instance with private Unix sockets and cleaned its state. [Protocol](PROTOCOL.md) · [Raw observations](../../benchmarks/results/local-postgres.json)

## Correct daily rows

All three routes executed their actual fixed SQL. The date watermark returned 10 units for December 1 after the late batch, against the independent truth of 16. The candidate and dbt full rebuild returned 16. December 3 remained at 8. For seven accepted semantic cases, the controls additionally check same-date correction, movement, last cancellation, older revision and resurrection. At the same prefix:

| Route | Matched accepted batches | Missing dates | Extra dates | Different units or counts | Replay and rejection |
|---|---:|---:|---:|---:|---|
| Date watermark | 1/7 | 1 | 4 | 6 | 1 replay and 1 rejection |
| Full rebuild | 7/7 | 0 | 0 | 0 | 1 replay and 1 rejection |
| Candidate | 7/7 | 0 | 0 | 0 | 1 replay and 1 rejection |

All 27 semantic rows, including duplicate and rejected attempts, are present. Each of the three deliberately injected comparator controls was detected. They remain a separate denominator.

## Timed work and resources

Each timing row is three new measured batches after fresh seeded warmups. The measurement spans the real invocation, publication where applicable and readback. Acceptance is recorded separately. p95 is nearest-rank and is the largest result in each group. CPU reports the median waited-child CPU time, which covers dbt invocation and SQL dispatch. The complete in-process application median CPU was 2.8–3.7 ms depending on route.

| Route and workload | Completed | Exact | Dates rewritten per batch | p50 / p95 (ms) | batches/s | Child CPU p50 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Watermark, sparse | 3/3 | 0/3 | 1 | 1,199.20 / 1,200.08 | 0.835 | 1,188.75 |
| Full, sparse | 3/3 | 3/3 | 16 | 1,166.70 / 1,170.26 | 0.858 | 1,163.92 |
| Candidate, sparse | 3/3 | 3/3 | 1 | 1,173.32 / 1,180.42 | 0.851 | 1,168.34 |
| Watermark, dense | 3/3 | 0/3 | 1 | 1,207.52 / 1,211.58 | 0.827 | 1,197.35 |
| Full, dense | 3/3 | 3/3 | 40 | 1,171.62 / 1,175.43 | 0.854 | 1,167.95 |
| Candidate, dense | 3/3 | 3/3 | 40 | 1,177.21 / 1,179.89 | 0.849 | 1,170.10 |
| Candidate two-thread trial, dense | 3/3 | 3/3 | 40 | 1,185.58 / 1,192.60 | 0.842 | 1,178.09 |

The sparse and dense accepted workload fingerprints are `283f63268a8a9fe4fa5506cd66a4f6a3208325d8e957e882e4388f0c29f42e65` and `7a65fd8175f33d5c94f519b9a65e0d511dcfcc0d695ea80ba523610300b9ee94`. All routes and repetitions use the same corresponding fingerprints. The sparse watermark left one different value/count per trial, with zero missing dates. The dense watermark misstated 39 dates per trial. The watermark dates count comes from its actual delta view, the full route counts built daily rows, and the candidate records all affected replacement or deletion dates.

Orchestrator peak RSS was **38,109,184 bytes**. Cumulative waited-child peak RSS was **182,779,904 bytes**. These are high-water values over the benchmark process and its waited child work. The PostgreSQL server's CPU and RSS were unmeasured. Peak figures cannot establish whole-host occupancy or sums.

## Tuning decision and limits

The compared wall times clustered around 1.17–1.21 seconds while parent application CPU remained in single-digit milliseconds. The waited dbt process dominated the measured CPU scope. The measurement does not separate import and parsing time from SQL dispatch or database execution. Two threads ran the same dependent candidate models and preserved exact results, but worsened dense median and p95. The predeclared improvement rule was missed. The installed default remains one thread.

In the sparse case selective publication rewrote 1 instead of 16 dates and retained exact contents. It showed no lower wall time than the full rebuild in this setup. Dense changes touched every date. Evidence is limited to this local host, authored data, short warmed tests and the specified profiles. Network storage, customer traffic, usage and distributed performance remain outside the experiment. A [later run at 100,000 events](SCALE.md) also found no time advantage.
