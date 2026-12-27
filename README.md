# MartReconcile

[![CI](https://github.com/it0615/martreconcile-oss/actions/workflows/hosted-ci.yml/badge.svg?branch=main)](https://github.com/it0615/martreconcile-oss/actions/workflows/hosted-ci.yml)

## 한국어 요약

- **문제**: 이미 마트에 있는 최신 날짜 이후만 처리하는 증분 모델은 늦게 도착한 이벤트, 날짜가 바뀐 정정, 취소를 놓칩니다. 이때도 not_null, unique 같은 dbt 테스트는 통과합니다.
- **하는 일**: 영향받은 날짜만 dbt로 다시 계산합니다. 원본 이력 전체를 따로 재계산한 값과 일치할 때만 PostgreSQL 마트에 반영합니다. 값이 틀린 날짜마다 그 값이 마지막으로 맞았던 배치 경계를 알려 줍니다. 그다음 배치가 반영되지 않았을 가능성을 보여 주지만, 외부에서 값을 고친 경우도 똑같이 보일 수 있습니다.
- **측정 결과**: 합성 시나리오 7개 배치 중 워터마크 방식은 1개, 이 도구와 전체 재계산은 7개 모두 맞았습니다. 10만 건에서는 1행만 다시 썼지만 전체 재계산(1,000행)보다 빠르지 않았습니다.
- **한계**: 신뢰할 수 있는 로컬 PostgreSQL 한 대와 합성 데이터로만 검증했습니다. 운영 부하, 분산 환경, 고가용성은 검증하지 않았습니다.

## Overview

MartReconcile is an on-premises dbt and PostgreSQL reconciliation tool for a daily quantity and active-key mart. The operator receives batches containing new events, late arrivals, date-moving corrections and cancellations. It checks the resulting dates and aggregate values against an independent recomputation from accepted source revisions.

A model that filters new rows by the latest date already in the mart can miss a revision that arrives later for an earlier day. An aggregate can also keep a stale row after its last active event moves to another date or is cancelled. Comparing the actual mart with an independent full calculation tests both values and row absence.

The initial scope is one trusted PostgreSQL instance with an owned schema, the project's fixed dbt models and authored inputs. See the [product specification](docs/SPEC.md), [market research](docs/phases/phase-01.md), [roadmap](docs/ROADMAP.md) and [verification progress](docs/PROGRESS.md).

## How it works

```mermaid
flowchart LR
  B[Event batches] --> H[(Accepted history)]
  H --> D[dbt: rebuild affected days in a private stage]
  D --> P{Whole mart equals full replay?}
  H --> O[Independent Python replay]
  O --> P
  P -->|yes, one transaction| M[(Daily mart)]
  P -->|no| R[Roll back and keep the old mart]
```

`reconcile` repeats the comparison on the published mart. For each wrong day it reports the last batch boundary at which the actual value was true. That is consistent with the next batch being unapplied, but an outside edit can look the same. See the [architecture](docs/ARCHITECTURE.md).

## Measured results

All data is synthetic. In the [original experiment](docs/evaluation/RESULTS.md), seven accepted batches covered a late arrival, corrections, a move, a cancellation and a reactivation:

| Route | Batches with an exact mart |
|---|---:|
| Date watermark | 1/7 |
| Full rebuild | 7/7 |
| MartReconcile | 7/7 |

A [later benchmark at 100,000 events](docs/evaluation/SCALE.md) found no speed advantage. For one late event, MartReconcile wrote 1 row in 2,198 ms and a full rebuild wrote 1,000 rows in 2,198 ms, both including the full check. About 2 seconds of each is dbt startup.

## Quick start

You need [uv](https://docs.astral.sh/uv/), Python 3.11 or newer, and PostgreSQL 17 `initdb` and `pg_ctl` on PATH.

```sh
git clone https://github.com/it0615/martreconcile-oss.git
cd martreconcile-oss
uv sync --locked --no-dev --no-editable
.venv/bin/python -I examples/replay.py
```

For a machine without network access, use the [offline release installation](docs/DEPLOYMENT.md#verify-the-downloaded-install).

The script starts and stops its own PostgreSQL cluster with a private Unix socket and no TCP listener. It sends the authored [batches](examples/fixtures) through the installed CLI, runs the real dbt models, reads actual rows over a separate PostgreSQL connection and verifies the published boundary. The late arrival changes December 1 from 10 to 16 units. Later movement and cancellation remove dates with no active keys. An exact replay preserves the existing sequence, and a conflicting revision is rejected in full. See [manual commands and recovery](docs/DEPLOYMENT.md#inspect-the-workflow).

See [verified publication and crash replay](docs/DEPLOYMENT.md#verify-the-downloaded-install) for the archived package, pinned dependencies and an actual SIGKILL recovery. [Benchmark results](docs/evaluation/RESULTS.md) · [Release gates](docs/evaluation/RELEASE.md)

## Limits

- One trusted local PostgreSQL 17 instance, one writer per schema and a fixed dbt project. It does not accept your own models.
- The full replay reads the whole event history on every publication, so its cost grows with the history.
- Batches hold at most 10,000 events.
- Production load, distributed operation and high availability are untested.

## Contribution record

The user set project direction, the private scope and verification requirements. AI agents wrote the code, SQL, tests, benchmark and documentation and performed the recorded executions. A separate AI reviewer inspected and reproduced the release gates. [Project history](docs/PROGRESS.md) · [About this copy](docs/PUBLIC_COPY.md)

## License

[MIT](LICENSE)
