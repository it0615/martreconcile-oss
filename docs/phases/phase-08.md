# Phase 08 · Evaluation & Performance Optimization

## Objective

실제 dbt/PostgreSQL에서 날짜 필터·전체 재빌드·후보의 결과와 처리 비용을 같고 재생 가능한 입력으로 비교한다.

## Specification

- **P08-R01**. 실행 전 평가 프로토콜에 고정 seed·자료 판본·생성 순서/크기, 워밍업·반복, 각 프로파일 분모와 기대값, 실제 DB/adapter/Python/OS/CPU/메모리/볼륨·캐시 조건, 시간·자원 계측 범위를 동결한다.
- **P08-R02**. (a) 실제 dbt의 최대 업무날짜 필터, (b) 독립 schema에서 실행한 실제 dbt 전체 재빌드, (c) 후보의 실제 dbt 영향 날짜 처리를 같은 승인된 history prefix에서 대조한다. **별도 참값**은 후보 상태·동일 집계 SQL을 공유하지 않는 full replay다. 단순 방법에 없는 기능은 ‘미지원’으로 분리하고 일부러 오류를 추가하지 않는다.
- **P08-R03**. 자작 3행의 늦은 도착과 별도로 반복 가능한 workload에서 평시 정순, 과거 날짜의 뒤늦은 신규, 순서 역전, 같은 날짜 정정, 날짜 이동, 마지막 키 취소/부활, 배치 동일/상충 중복을 고정한다. 두 개 이상의 작업량/변경 밀도로 비교하고 수락된 배치와 거절 배치의 분모를 분리한다.
- **P08-R04**. 각 경계에서 oracle 대비 틀린 날짜 수를 누락·여분·값/건수로 구분하고 작업 전체 및 맞은 배치 수, 정상 처리·미지원/오류, 영향을 받은 날짜·실제로 다시 쓴 날짜, 시간 p50/nearest-rank p95·배치/초 또는 행/초, CPU·RSS를 기록한다. DB·dbt·CLI별 측정 가능 범위를 적고 GPU/VRAM은 미사용이다.
- **P08-R05**. 동작이 같은 전후 판본에서 프로파일링한 병목 하나의 수정 또는 기각한 최적화 가설을 같은 입력·판본 조건으로 비교한다. 예컨대 전체 스캔이 지배하는지 또는 dbt startup이 지배하는지 실제 계측해 결정한다. 후보가 항상 더 빠르거나 전 영역을 읽지 않았다고 추정하지 않는다.
- **P08-R06**. 불일치 검출기에 누락·여분·값 오류를 각각 따로 주입해 정답을 알고 검증한다. 본 workload의 실제 마트 오류, 고의의 detector control, 부하성 자료의 결과를 합산하지 않는다. 행별 원자료 및 독립 요약으로 주장한 숫자를 재계산할 수 있어야 한다.

## Dependencies

P07 병합·재검증, 실제 PostgreSQL·고정 dbt 두 비교 모델과 후보, 독립 원장 oracle. 벤치마크 스키마들은 기존 사용자 DB와 분리한다.

## Implementation Plan

1. `docs/evaluation/PROTOCOL.md`와 `benchmarks/`에 원자료/기대 고정, workload 입력 hash, 초기 DB 상태/정리, 최초 설치와 반복 처리 범위를 남긴다. 제안 규모는 작은 손계산 자료 및 수백~수천 키의 자작 조합이다. 선택한 실제 수와 반복 횟수는 측정 전에 확정한다.
2. 같은 환경에서 세 경로를 각각 초기 상태부터 재생한다. 공통 성능 경로는 적어도 3회 반복하고 소수 표본의 p95가 최댓값이 될 수 있음을 명시한다. 동등하지 않은 연산의 절대 시간은 범위를 적는다.
3. timing/SQL 계측으로 병목을 찾고 안전한 변경의 전후를 반복한다. 입력 hash·버전·정답 검증·실제로 다시 쓴 날짜와 resource semantics를 원자료에 남긴다. 세 오류 control은 별도 집계한다.
4. 독립 검토자는 raw에서 손계산 예, mismatch 분모·값, percentile·처리량·자원과 미측정 항목을 재구성한다. 상업 품질·고객 트래픽·클러스터 성능 주장을 제외한다.

## Deliverables

동결 평가 방법, 실제 세 경로의 소스/명령·독립 oracle, 자작 입력 지문·행별 결과·시도 수, 요약기와 `docs/evaluation/RESULTS.md`, 성능 수정/기각 근거.

## Acceptance Criteria

- **P08-A01**. 실제 dbt·PG 세 경로와 독립 oracle에 대해 고정 입력의 배치/날짜/오류 결과, 분모 및 비교 시점을 재계산한다.
- **P08-A02**. 두 workload 조건·반복, latency/throughput·CPU/RSS와 계측 범위·최적화 전후 또는 기각이 재현된다.
- **P08-A03**. 인위 오류 세 종류와 제품 실제 결과를 구별하고 관측되지 않은 성능·도입·분산 운영 주장을 하지 않는다.

## Test Cases

- **P08-T01** (R01–R04, A01/A02). 고정 seed/해시·workload/반복·환경을 복원하고 세 경로의 행별 출력과 독립 oracle의 날짜·건수·합 비교를 재계산한다.
- **P08-T02** (R02–R04, R06, A01/A03). 3행 반례, 이동·삭제·거절·재생 기대치와 별도 누락/여분/값 control의 검출을 독립 SQL/참값으로 확인한다.
- **P08-T03** (R01, R04–R06, A02/A03). 같은 입력 전후의 실제 병목·분모·percentile·메모리 단위를 원자료에서 재계산한다. 속도 개선이 관측되지 않았으면 원인과 한계를 그대로 남긴다.

## Risk & Mitigation

Python이나 dbt startup, 운영체제 캐시, SQL 계획 및 checkpoint 조건이 영향을 준다. 초기화와 주기별 측정 범위를 적고 전체 재빌드의 비용과 결과 정확도를 별개로 보고한다.

## Verification Report

`0ed4f82`에서 평가 조건을 먼저 기록하고, 요약기의 누락을 RED로 재현했다. [측정 결과](../evaluation/RESULTS.md)에서 실제 세 dbt 경로의 날짜 오류, 두 반복 workload, 비교용 스레드 trial 및 detector control을 구분한다. [원자료](../../benchmarks/results/local-postgres.json)에 기대와 실제 날짜 행, 입력 지문 및 각 시도의 처리 상태를 남겼다. 독립 재계산과 exact head·병합 회귀는 [PR #8](https://github.com/it0615/martreconcile/pull/8)에 기록한다.
