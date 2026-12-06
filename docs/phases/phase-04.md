# Phase 04 · Repository & Engineering Foundation

## Objective

새 환경에서 설치한 CLI가 패키지에 포함한 dbt 프로젝트를 찾고, 관계없는 사용자 데이터베이스를 건드리지 않고 개발·검사할 수 있게 한다.

## Specification

- **P04-R01**. Python 패키지/CLI·고정 dbt 프로젝트·adapter의 파일 배치와 필요한 Python/dbt/PostgreSQL 판본을 명시한다. wheel과 소스에 모델·매크로·프로젝트 설정이 실려야 한다. 사용자가 넣는 데이터와 credentials·생성 로그는 제외한다.
- **P04-R02**. 개발 도구·빌드·런타임 호환 버전과 재현 방법을 고정하고 두 지원 Python 판본의 unit/정적 검사·설치 smoke를 제공한다. PostgreSQL로 실행한 실제 검증과 어댑터 없는 빠른 검사를 구분한다.
- **P04-R03**. 비루트 Docker·Compose·버전 확인·빌드·체크 스크립트와 CI를 제공한다. 테스트 전용 이름·소켓·DB 또는 임시 전용 컨테이너를 명시하고 다른 DB에 접속·초기화하지 않는다. 런타임의 원격 사용통계와 자동 설치/패키지 다운로드를 비활성화한다.
- **P04-R04**. README·AGENTS·CHANGELOG·LICENSE·.gitignore·.env.example, 네 종류의 tests·scripts·benchmarks·workflow 및 문서를 실제 명령으로 구성한다. 기술적 선결조건과 오프라인 자산 준비를 실행 단계와 구분한다.

## Dependencies

P03 병합·회귀, working Python·PostgreSQL·dbt adapter를 준비할 수 있는 환경. 이 단계에 새로운 핵심 정정 알고리즘을 넣지 않는다.

## Implementation Plan

1. 새 휠을 새 임시 venv에서 설치해 도움말·version과 dbt 프로젝트 리소스의 존재를 검사하는 smoke를 먼저 작성한다.
2. `pyproject.toml`, `src/martreconcile/`, dbt 프로젝트·모델/매크로 자원, tests 구조, Docker·Compose, scripts/workflow를 구성한다. 둘 이상의 Python에서 정적·단위 검사를 돌리고 최소 한 실제 호환 조합에서 dbt adapter 확인/parse를 수행한다.
3. 네트워크 의존성이 있는 wheelhouse/이미지 준비와 새 네트워크 분리 환경에서의 런타임 사용을 나눈다. P10에서 배포할 구성과 오프라인 설치 절차를 DEPLOYMENT에 넣는다.

## Deliverables

초기 wheel·소스·런타임 자원, tools/adapter 판본, Docker/Compose 및 CI, 새 설치 스모크·실제 dbt parse 결과, 단계 추적.

## Acceptance Criteria

- **P04-A01**. checkout 밖에서 설치 CLI와 묶인 dbt 자원을 찾으며 지원 인터프리터 검사가 실제로 실행된다.
- **P04-A02**. 전용 환경에서 dbt 판본·adapter와 parse를 확인한다. 컨테이너·설정·archive에 사설 설정/DB/원자료가 없고 오프라인 설계가 분명하다.

## Test Cases

- **P04-T01** (R01, R02, R04, A01). wheel과 소스 묶음의 모델 경로·설치 import 위치·version·도움말·두 Python 검사 결과를 확인한다.
- **P04-T02** (R01–R04, A02). ephemeral profile로 dbt를 parse하고 Docker 비루트/Compose·CI·telemetry 설정 및 실제 사용한 판본을 확인한다. 컴퓨터에 별도로 설치된 dbt를 검증 없이 제품의 일부로 간주하지 않는다.

## Risk & Mitigation

소스 checkout에서 성공한 dbt 실행은 wheel의 SQL 누락을 가릴 수 있다. 설치된 경로와 실제 읽은 프로젝트를 확인하고, 데이터베이스가 필요한 시험은 소유가 확인된 disposable 환경에서만 실행한다.

## Verification Report

설치 모듈이 없을 때 두 검사가 RED였다. wheel의 프로젝트·모델·매크로와 실제 adapter parse를 checkout 밖의 새 환경에서 확인한다. 네트워크를 쓰는 의존성 캐시 준비와 런타임 파싱은 분리했다. 실제 마트 계산은 Phase 06에서 새 PostgreSQL로 검증한다. 두 Python, 제약된 Docker, 독립 head/병합 결과는 [PR #4](https://github.com/it0615/martreconcile/pull/4)에 기록한다.
