# Phase 01 · Problem Definition & Market Research

## Objective

데이터 엔지니어가 뒤늦게 도착한 거래의 정정·취소를 일별 집계에 반영하고, 같은 원자료를 처음부터 독립적으로 계산한 결과와 실제 PostgreSQL 마트를 대조할 수 있게 한다. 제품 이름은 **MartReconcile**이다.

## Specification

- **P01-R01**. 대상은 로컬 PostgreSQL과 dbt로 일별 수량과 살아 있는 업무 키의 개수를 제공하는 담당자다. 사건의 업무 날짜, 도착 배치, 업무 키별 정정 순서를 구별한다. 날짜 이동과 취소로 비게 된 날짜는 기존 행도 제거되어야 한다.
- **P01-R02**. [빅밸류 직무](https://zighang.com/recruitment/bdc210b1-d6d4-426c-8b9e-8ee14e1e92c5)는 수집·적재, dbt 변환 및 고객 데이터 산출물 배포를 다룬다. [접수 11/13~12/13](https://www.jobkorea.co.kr/Recruit/GI_Read/50359399), 신입·경력이다. [에코마케팅 직무](https://zighang.com/recruitment/b70dd8b4-6e23-4ac2-9417-33c2ef8834e5)는 마트·배치 데이터 처리와 품질 검사를 다뤘다. [접수 11/9~11/22](https://lab.incruit.com/jobs/2611090004901), 신입 전형의 관련 경험 조건을 분리한다. 해당 조직의 장애나 제품 구매를 추정하지 않는다.
- **P01-R03**. [dbt 증분 및 전체 재빌드](https://docs.getdbt.com/docs/build/incremental-models), [dbt-audit-helper의 관계 비교](https://github.com/dbt-labs/dbt-audit-helper), [SQLMesh 기간 재처리](https://sqlmesh.readthedocs.io/en/stable/concepts/plans/#restatement-plans)가 이미 지원하는 일을 구분한다. 이 제품은 제한된 업무 규칙에서 늦은 사건의 실제 마트 값·행 삭제·배치 재생을 독립 참값과 비교하는 운영 사례다.
- **P01-R04**. 자작 사례를 고정한다. 12월 1일 10개와 12월 3일 8개를 처리한 뒤 12월 1일에 속하는 새로운 6개가 오면 일별 합계는 16과 8이어야 한다. 사건이 이전 날짜에서 새 날짜로 옮겨지거나 마지막 사건이 취소된 경우 남아서는 안 되는 행의 부재까지 판정한다.
- **P01-R05**. 신뢰하는 로컬 PostgreSQL, 고정된 자체 dbt 프로젝트, 자작 배치와 독립 참값을 사용한다. 외부 고객 DB·업무 자료, 실행 가능한 사용자 제공 SQL/매크로, 실시간 스트리밍, GPU·LLM, 클라우드·Databricks 및 고객 SLA는 지원 주장에 넣지 않는다.

## Dependencies

공개 직무·기술 문서와 자작 집계 수치가 필요하다. 제품 DB나 코드의 선행 구현은 필요하지 않다.

## Implementation Plan

1. README와 `docs/SPEC.md`에 사용자 결정, 최초 배치와 늦은 배치의 표, 원자료 전체 재계산과 키/값을 대조하는 이유를 적는다.
2. `docs/ROADMAP.md`, `docs/PROGRESS.md`, `docs/REQUIREMENTS_TRACEABILITY.md`, `AGENTS.md`에 역할·선행 단계·추적·TDD·head 검토/CI·병합 후 회귀를 정한다.
3. 다음 세 반례를 독립적으로 읽고 기대값을 재현한다. 최초 시장 조사와 실제 제품 검증을 분리하고 다음 단계의 코드는 이 PR에 넣지 않는다.

## Deliverables

대상 직무·대안·제품 경계를 담은 README와 명세, 10단계 로드맵, 추적/진행 자료, 프로젝트 규칙, `docs/phases/phase-01.md` 및 문서 검증 기록.

## Acceptance Criteria

- **P01-A01**. 두 공고의 역할·접수와 기존 공개 도구들의 범위, 새로 시험할 사용자 업무가 일치한다.
- **P01-A02**. 늦은 도착에서 10→16, 날짜 이동·마지막 취소에서의 필요 행·불필요 행을 사람이 예측하고 독립 참값의 역할을 설명할 수 있다.

## Test Cases

- **P01-T01** (R01–R03, A01). 공개 원문에서 dbt·마트·품질 업무와 기존 구현의 차이를 읽어 확인한다. 회사가 제시하지 않은 수요·인프라 성과를 적지 않는다.
- **P01-T02** (R01, R04, A02). 최초 두 행과 뒤늦은 한 행의 날짜별 개수·합, 이동/취소로 빈 날짜의 결과를 종이로 재생한다. 키 제약 통과만으로 참값 일치를 선언하면 실패다.
- **P01-T03** (R03–R05, A01/A02). 단순 필터·전체 재계산·예정 제품을 구분하고 테스트 DB의 결과를 고객 운영·분산·실시간 보장으로 일반화하지 않는지 확인한다.

## Risk & Mitigation

두 기술 공고가 이 제품의 구매자라는 근거는 없다. 고정 예시에서 확인하는 집계 누락만 주장한다. 업무 규칙·자료 접근이 다른 환경에는 별도의 독립 대조가 필요하다.

## Verification Report

문서가 없을 때 세 계약 검사에서 요구표·시나리오 누락을 확인했다. 표로 다시 계산한 12월 1일 합계는 10→16이고, 날짜 이동 뒤 12월 3일과 마지막 취소 뒤 12월 2일은 행이 없다. 문서 검증은 세 개 모두 통과했다. 독립 원문 검수, 정확한 head, CI 및 병합 후 회귀는 [PR #1](https://github.com/it0615/martreconcile/pull/1)에 기록한다.
