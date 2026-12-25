# Development progress

| Phase | Work and independent evidence |
|---|---|
| 01 | The [problem definition](phases/phase-01.md) freezes the business dates, example outcomes and relationship to prior tools. [PR #1](https://github.com/it0615/martreconcile/pull/1) records head review and verified main. |
| 02 | [Input and reconciliation contract](phases/phase-02.md) freezes strict types, revision and fingerprint semantics, work boundaries and exact differences. [PR #2](https://github.com/it0615/martreconcile/pull/2) records exact-state verification. |
| 03 | [Architecture and design](phases/phase-03.md) separate dbt staging, PostgreSQL publication and independent replay. [PR #3](https://github.com/it0615/martreconcile/pull/3) records the reviewed head and main checks. |
| 04 | [Package foundation](phases/phase-04.md) builds wheel/sdist, bundles fixed models and confirms actual adapter parsing without a database. [PR #4](https://github.com/it0615/martreconcile/pull/4) records exact head and merged checks. |
| 05 | [Core engine](phases/phase-05.md) implements strict batch parsing, canonical fingerprint, revision conflict validation and an independent daily oracle. [PR #5](https://github.com/it0615/martreconcile/pull/5) records exact head and merged checks. |
| 06 | [Actual PostgreSQL and dbt](phases/phase-06.md) connect accepted revisions, fixed staged models, atomic verified publication and real interruption recovery. [PR #6](https://github.com/it0615/martreconcile/pull/6) records the independent head and merged results. |
| 07 | [Operator replay](phases/phase-07.md) exercises the installed CLI, actual dbt, explicit boundaries and separate SQL in a disposable cluster. [PR #7](https://github.com/it0615/martreconcile/pull/7) records exact-head and merged checks. |
| 08 | [Actual benchmark](phases/phase-08.md) compares date watermark, full rebuild and fixed affected-day DBT against separate full truth. [PR #8](https://github.com/it0615/martreconcile/pull/8) records verification. |
| 09 | [Reliability](phases/phase-09.md) verifies stage ownership, restrictive cleanup, preserved state and bounded metadata audit. [PR #9](https://github.com/it0615/martreconcile/pull/9) records whole-source review and merged results. |
| 10 | [Private release](phases/phase-10.md) adds exact-commit artifacts, a real dependency wheelhouse, independent installation and fault replay, and attributed career material. [PR #10](https://github.com/it0615/martreconcile/pull/10) records exact verification. |
| After 0.1.0 | Unreleased maintenance: a [locale-independent PostgreSQL start](../tests/integration/test_cluster_locale.py), [dbt tests and boundary matching](../tests/integration/test_dbt_models.py), a [scale benchmark](evaluation/SCALE.md) and [hosted CI](../.github/workflows/hosted-ci.yml). An independent review was done on commit `30ef0c6`. Fixes followed for the boundary-match wording and a test-part timeout. This work did not follow the phase process above. |
