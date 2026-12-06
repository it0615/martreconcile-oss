# MartReconcile portfolio

MartReconcile is an on-premises dbt/PostgreSQL tool for daily quantity and active-key reconciliation. Delivery time and business date serve different purposes. A late revision can change yesterday's rows, move a key between two dates or retire the last key on a day.

## Design and technical decisions

Python checks inputs and immutable revisions. dbt models derive affected days and recalculate replacement aggregates from accepted historical data in a private stage. One PostgreSQL transaction replaces affected dates and advances published progress only after the independent full replay agrees. Operator snapshots and structured audit expose work that is accepted, published or interrupted. [Architecture](ARCHITECTURE.md)

| Decision | What it proves and costs |
|---|---|
| Immutable business revisions and canonical batch fingerprint | A repeated delivery resolves to one identity, while a conflicting body for an existing key and revision rejects the entire batch. |
| Old and new affected dates | A date move can update the destination and remove a stale group in the origin. A sparse change can reduce writes. |
| Private dbt stage and PostgreSQL transaction | A dbt success creates a candidate stage. The published mart and progress commit together only after full parity. |
| Independent full replay | Detects missing, extra and incorrect values from immutable inputs independently of the dbt selection. It adds work at publication and for operator checks. |

The installed demo independently queries the real PostgreSQL table. A late 6 changes the first date from 10 to 16 while the second stays at 8. An owned subprocess can stop after dbt staging and the duplicate-safe resume still publishes the correct boundary. In seven semantic benchmark cases, the candidate and full rebuild matched 7/7 and the date watermark matched 1/7. Across three sparse repeats the candidate rewrote one day versus a full rebuild's 16. Mean or tail improvements are not inferred from that count. The observed medians were 1,173.32 ms for candidate and 1,166.70 ms for full. The tested two-thread trial did not meet its threshold. [Actual raw and results](evaluation/RESULTS.md) · [Runbook](RELIABILITY.md)

The evidence covers authored local workloads with one PostgreSQL 17 host, trusted operator and tested adapter. Useful follow-up work would evaluate history scale, batched model startup and the cost/safety of the full precommit replay. Customer adoption, distributed scheduling and availability remain outside evidence.

## Résumé lines

- Initiated MartReconcile and set the on-premises, private-release and independently verified acceptance constraints.
- MartReconcile reconciles late, moved and cancelled revisions using actual dbt models, PostgreSQL publication and an independent immutable-history oracle.
- AI-run measurement matched the candidate's seven semantic batches and observed one sparse day rewrite versus a full rebuild's sixteen.
- The project records safe resumption, actual local benchmark limits and platform-specific offline installation.

## Contribution record

The user set project direction, the private scope and verification requirements. AI agents wrote the code, SQL, tests, benchmark and documentation and performed the recorded executions. A separate AI reviewer inspected and reproduced the release gates. [Project history](PROGRESS.md)
