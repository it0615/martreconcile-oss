# Requirements traceability

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P01-R01 | P01-A01, P01-A02 | [Daily mart and operator decision](SPEC.md) | P01-T01, P01-T02 |
| P01-R02 | P01-A01 | [Public market evidence](phases/phase-01.md#specification) | P01-T01 |
| P01-R03 | P01-A01, P01-A02 | [Existing dbt and SQLMesh capabilities](phases/phase-01.md#specification) | P01-T01, P01-T03 |
| P01-R04 | P01-A02 | [Expected daily rows](SPEC.md#expected-daily-rows) | P01-T02, P01-T03 |
| P01-R05 | P01-A02 | [Operating scope](SPEC.md#scope) | P01-T03 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P02-R01 | P02-A01 | [Versioned batch input](SPEC.md#version-1-batch-input) · P05 validation | P02-T01 |
| P02-R02 | P02-A01, P02-A02 | [Revision rules](SPEC.md#revision-and-replay-rules) · P05 source and oracle | P02-T01, P02-T02 |
| P02-R03 | P02-A01 | [Whole-batch and fingerprint rules](SPEC.md#revision-and-replay-rules) · P05/P06 durability | P02-T01, P02-T02 |
| P02-R04 | P02-A02, P02-A03 | [Expected daily rows](SPEC.md#expected-daily-rows) · P06 real dbt output | P02-T02, P02-T03 |
| P02-R05 | P02-A03 | [Read and commit boundaries](SPEC.md#operator-commands-and-read-boundaries) · P06 recovery | P02-T03 |
| P02-R06 | P02-A02, P02-A03 | [Independent reconciliation](SPEC.md#operator-commands-and-read-boundaries) · P05 oracle/P06 PostgreSQL | P02-T03 |
| P02-R07 | P02-A03 | [Commands and stable errors](SPEC.md#operator-commands-and-read-boundaries) · P07/P09 operation | P02-T03 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P03-R01 | P03-A01, P03-A02 | [Relation and writer table](ARCHITECTURE.md#sources-and-publication) | P03-T01 |
| P03-R02 | P03-A01, P03-A02 | [Affected days and stale row removal](adr/0001-staged-dbt-publish.md) | P03-T01 |
| P03-R03 | P03-A01, P03-A02 | [Separate stages and publication interruption](ARCHITECTURE.md#process-interruption) | P03-T01, P03-T02 |
| P03-R04 | P03-A02, P03-A03 | [Full independent oracle and snapshot](adr/0002-independent-oracle.md) | P03-T02 |
| P03-R05 | P03-A03 | [Owned local runtime](DEPLOYMENT.md), [trust boundary](ARCHITECTURE.md#independent-comparison-and-trust) | P03-T03 |
| P03-R06 | P03-A03 | [Candidate and baseline choices](adr/0001-staged-dbt-publish.md), [independent oracle](adr/0002-independent-oracle.md) | P03-T03 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P04-R01 | P04-A01, P04-A02 | [Pinned package](../pyproject.toml), [wheel integration](../tests/e2e/test_installed.py) | P04-T01, P04-T02 |
| P04-R02 | P04-A01, P04-A02 | [Two installed test environments](../scripts/ci.sh) | P04-T01, P04-T02 |
| P04-R03 | P04-A02 | [Isolated container](../docker-compose.yml), [actual dbt profile](../src/martreconcile/dbt_runtime.py) | P04-T02 |
| P04-R04 | P04-A01, P04-A02 | [Deployment guide](DEPLOYMENT.md), [on-prem CI](../.github/workflows/on-prem-ci.yml) | P04-T01, P04-T02 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P05-R01 | P05-A01 | [Strict normalized input and canonical bytes](../src/martreconcile/engine.py) | P05-T01 |
| P05-R02 | P05-A01 | [Batch conflict checks](../tests/unit/test_engine.py) | P05-T01 |
| P05-R03 | P05-A01, P05-A02 | [Independent full oracle](../src/martreconcile/oracle.py), [fixed and permuted inputs](../tests/unit/test_engine.py) | P05-T01, P05-T02, P05-T03 |
| P05-R04 | P05-A02 | [Missing, extra and mismatched comparison](../src/martreconcile/oracle.py) | P05-T02, P05-T03 |
| P05-R05 | P05-A01, P05-A02 | [Seeded exact integers and upgrade/delete checks](../tests/unit/test_engine.py) | P05-T01, P05-T02 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P06-R01 | P06-A01, P06-A02 | [PostgreSQL ownership and version ledger](../src/martreconcile/db.py), [real contention tests](../tests/integration/test_postgres.py) | P06-T01, P06-T02 |
| P06-R02 | P06-A01, P06-A02 | [Affected date model](../src/martreconcile/dbt_project/models/affected_days.sql), [daily stage model](../src/martreconcile/dbt_project/models/daily_stage.sql) | P06-T01, P06-T03 |
| P06-R03 | P06-A02 | [Published transaction and resume](../src/martreconcile/db.py), [three real process stops](../tests/integration/test_postgres.py) | P06-T02, P06-T03 |
| P06-R04 | P06-A01, P06-A02 | [Separate real connections and dbt failure](../tests/integration/test_postgres.py) | P06-T02, P06-T03 |
| P06-R05 | P06-A01, P06-A02 | [Installed commands](../src/martreconcile/cli.py), [fixed dbt invocation](../src/martreconcile/dbt_runtime.py) | P06-T01, P06-T02, P06-T03 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P07-R01 | P07-A01, P07-A02 | [Operator instructions](DEPLOYMENT.md#inspect-the-workflow), [installed demo](../examples/replay.py) | P07-T01, P07-T03 |
| P07-R02 | P07-A01, P07-A02 | [Boundary-aware CLI](../src/martreconcile/cli.py) and [actual published dates](../src/martreconcile/db.py) | P07-T01, P07-T02 |
| P07-R03 | P07-A01, P07-A02 | [Authored batches](../examples/fixtures) and [separate SQL evidence](../tests/e2e/test_demo.py) | P07-T01, P07-T02, P07-T03 |
| P07-R04 | P07-A02 | [Replay privacy](../tests/e2e/test_demo.py), [guide limitations](DEPLOYMENT.md#inspect-the-workflow) | P07-T02, P07-T03 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P08-R01 | P08-A01, P08-A02 | [Frozen protocol](evaluation/PROTOCOL.md) | P08-T01, P08-T03 |
| P08-R02 | P08-A01, P08-A03 | [Actual dbt routes and immutable independent truth](../benchmarks/evaluate.py) | P08-T01, P08-T02 |
| P08-R03 | P08-A01, P08-A02, P08-A03 | [Deterministic scenarios and workload construction](../benchmarks/evaluate.py) | P08-T01, P08-T02 |
| P08-R04 | P08-A01, P08-A02, P08-A03 | [Raw attempt and row evidence](../benchmarks/results/local-postgres.json), [quantitative results](evaluation/RESULTS.md) | P08-T01, P08-T02, P08-T03 |
| P08-R05 | P08-A02, P08-A03 | [DBT thread experiment and decision](evaluation/RESULTS.md) | P08-T03 |
| P08-R06 | P08-A01, P08-A02, P08-A03 | [Separate detector controls and recomputation](../benchmarks/summarize.py), [report](evaluation/RESULTS.md) | P08-T02, P08-T03 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P09-R01 | P09-A01, P09-A02, P09-A03 | [Owner and input boundaries](RELIABILITY.md#owned-scope), [fixed child invocation](../src/martreconcile/dbt_runtime.py) | P09-T01, P09-T03 |
| P09-R02 | P09-A01, P09-A02, P09-A03 | [Owned stage handling](../src/martreconcile/db.py) and [actual PG regressions](../tests/integration/test_postgres.py) | P09-T01, P09-T02, P09-T03 |
| P09-R03 | P09-A02, P09-A03 | [Bounded audit and operational workflow](RELIABILITY.md#trace-a-sequence) | P09-T01, P09-T03 |
| P09-R04 | P09-A01, P09-A02, P09-A03 | [Direct reads during interruption and actual held lock](../tests/integration/test_postgres.py) | P09-T02, P09-T03 |
| P09-R05 | P09-A03 | [Whole-source independent review gate](phases/phase-09.md#verification-report) | P09-T03 |

| Requirement | Acceptance | Implementation or evidence | Checks |
|---|---|---|---|
| P10-R01 | P10-A01, P10-A03 | [Eight mandatory gates and complete history](evaluation/RELEASE.md), [source trace contract](../tests/test_documentation.py) | P10-T01, P10-T04 |
| P10-R02 | P10-A01, P10-A02 | [Exact-source builders and wheelhouse](../scripts/build-release.py), [installed artifact test](../tests/e2e/test_release_assets.py), [private release](evaluation/RELEASE.md) | P10-T01, P10-T02 |
| P10-R03 | P10-A02, P10-A03 | [Downloaded checksums, fresh environment and actual adapter/PG](DEPLOYMENT.md#verify-the-downloaded-install) | P10-T02, P10-T03 |
| P10-R04 | P10-A02, P10-A03 | [Real dbt interrupted operator replay](../examples/replay.py), [external SQL verification](../tests/e2e/test_demo.py) | P10-T02, P10-T03, P10-T04 |
| P10-R05 | P10-A02, P10-A03 | [Contribution record](../README.md#contribution-record), portfolio and interview guide (original repository only), [actual setup](DEPLOYMENT.md) | P10-T03, P10-T04 |
| P10-R06 | P10-A01, P10-A02, P10-A03 | [Independent score and artifacts](evaluation/RELEASE.md#scorecard), [scope](RELIABILITY.md), [exact tracked source](../tests/e2e/test_release_assets.py) | P10-T01, P10-T02, P10-T04 |
