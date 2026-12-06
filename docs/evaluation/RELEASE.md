# Private release verification

The candidate package is **0.1.0**. Release acceptance requires all eight mandatory gates. The independently scored target is at least 90/100. The release supplements its portable application wheel with a dependency wheelhouse verified for CPython 3.11 on macOS arm64.

| Gate | Required evidence | Verify through |
|---|---|---|
| G1 real core function | Actual dbt stage and PostgreSQL aggregate, late 10→16, movement, deletion, same-ID replay and explicit conflict | [Clean release demo](../DEPLOYMENT.md#verify-the-downloaded-install) |
| G2 acceptance | 53 requirement IDs and ten phase contracts with every acceptance and trial mapped | [Traceability](../REQUIREMENTS_TRACEABILITY.md) |
| G3 CI and regression | Exact head and main status ✓ for phase PRs, dual installed Python checks and relevant Docker smoke | [Project progress](../PROGRESS.md) |
| G4 on-prem deployment | Brand-new venv installs actual dbt and adapter from downloaded wheels offline, then connects to private PostgreSQL | [Offline wheelhouse instructions](../DEPLOYMENT.md#verify-the-downloaded-install) |
| G5 actual benchmark | Recalculate real dbt watermark, full and candidate from raw rows, independent truth and isolated controls | [Benchmark results](RESULTS.md) |
| G6 scoped security | Whole-source inspection, owned schema and staging protection, reported boundaries and resolved blockers | [Phase 09 and runbook](../RELIABILITY.md) |
| G7 independent final review | Independent reviewer, exact candidate SHA, reproduced commands, scope and findings | [Phase 10 PR](https://github.com/it0615/martreconcile/pull/10) |
| G8 private release and docs | Tag/merge SHA, downloaded asset SHA and content, validated SQL modules and runtime | [Private release](https://github.com/it0615/martreconcile/releases/tag/v0.1.0) |

## Scorecard

| Category | Maximum | Independent score | Evaluation basis |
|---|---:|---:|---|
| S1 Core function | 20 | — | Actual final rows, prior-day change and recovery |
| S2 Architecture and code | 15 | — | Immutable ledger, real dbt staging, atomic PostgreSQL publication and full guard |
| S3 Testing | 15 | — | Four layers, separate SQL connections, real fault gates and repeatability |
| S4 Quantitative evidence | 15 | — | Actual comparison methods, raw observations and tuning decision |
| S5 Operational use | 10 | — | Healthy, pending and failed job states, audit and clear recovery |
| S6 On-premises deployment | 10 | — | Offline dependency archive and fresh real dbt/PG work |
| S7 Documentation | 5 | — | Architecture, roles, runbook and evaluated scope |
| S8 Security | 5 | — | Owned PostgreSQL, bounded local profile, sensitive data and ownership checks |
| S9 Portfolio | 5 | — | Attributed contribution, evidence and interview guide |
| **Total** | **100** | **—** | Target 90 alongside all mandatory gates |

The dashes represent independent score decisions that remain to be recorded during candidate preparation. The PR and private release receipts carry the exact checked SHAs, eight gate verdicts, downloaded checksums and nine category decisions.

## Verification records

The package test builds from a specified Git commit, compares every source member to its Git blob, installs the wheel into a new environment outside the checkout and parses the packaged SQL using the actual adapter. The separate release rehearsal installs every dependency from the prepared wheelhouse and runs the actual PostgreSQL and dbt chronology. A forced child stops after dbt has created a private stage and before publication. The parent inspects the previous visible rows and stage independently and a new command must recover and produce the correct published boundary. Compare the latter with the frozen benchmark under the recorded version scope.

The implementation rehearsal used source commit `e9a2aa7a87fc70c5e5db6cbbd180c0b8b6a022ac`. The outer three-asset manifest and internal wheelhouse manifest matched their named files. A new macOS arm64 CPython 3.11 environment and empty dependency caches installed exclusively from the assets under a network-denying profile with Unix sockets permitted. `pip check`, installed version and actual dbt parse passed. The PostgreSQL stage contained 16 units and two active keys while the published December 1 still held 10 units and one key. The test killed its owned child with SIGKILL before publication, resumed published sequence 1→2, recorded the interrupted attempt and removed its stage. Separate SQL observed the final December 1 row with 16 units and two keys after movement and cancellation. The sentinel and isolated cluster cleanup both verified.
