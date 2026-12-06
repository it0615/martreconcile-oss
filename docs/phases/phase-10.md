# Phase 10 · Release & Portfolio

## Objective

검증된 비공개 릴리스를 원격에서 내려받아 깨끗한 오프라인 환경에서 설치하고 실제 dbt/PostgreSQL 마트가 늦은 정정·이동·삭제·재생을 처리하는지 독립 인수한다.

## Specification

- **P10-R01**. 1~10단계 요구/인수/시험을 실제 코드·증거에 연결한다. 필수 8개 조건은 핵심 기능 실물, 필수 인수 기준, 필수 시험/CI, 온프레미스, 실벤치마크, 범위 내 치명 결함 조치, 독립 최종 검토, GitHub release와 실행문서다. 미충족 조건이 있으면 점수와 관계없이 미완료다.
- **P10-R02**. 독립 검토한 PR head CI·병합·병합본 회귀 뒤 태그와 비공개 GitHub Release를 발행한다. wheel·소스 묶음·체크섬, 오프라인 지원 대상에 필요한 고정 dependency 자산 또는 동등한 설치 가능한 컨테이너 자산·lock/목록을 제공한다. 공식 PostgreSQL 설치 또는 별도 준비를 요구하면 지원판의 전제와 오프라인 준비법을 명시한다.
- **P10-R03**. 원격 자산을 새로 받아 체크섬 파일의 정확한 이름·실제 해시·GitHub digest 및 태그의 코드/dbt SQL 일치를 조회한다. checkout·기존 사용자 패키지·인터넷 install에 의존하지 않는 새 환경에서 wheel 및 실제 adapter/dbt를 설치해 실행한다. 패키지를 확보하는 온라인 준비와 네트워크를 차단한 실행/설치를 구분한다. 지원을 검증한 OS·CPU·Python·PostgreSQL 판본을 특정한다.
- **P10-R04**. 설치본과 실제 DB에서 초기→늦은 신규(10→16)→이동→마지막 삭제, 동일 중복 및 조회, 상충 배치 거절, 중단/재시작 및 독립 전량 대조를 수행한다. 별도 SQL/비공유 oracle와 출력 일치·빈 행의 부재·처리 진도·작업 소유 정리를 기록한다.
- **P10-R05**. README 설치·실제 데모, 아키텍처 그림, 실행/장애대응, 정량평가·실패·개선·제약, 이력서 3~5줄·상세 포트폴리오·면접 Q&A·1분/5분 발표와 핵심 소스/SQL/시험의 학습 순서를 제공한다. AI 구현·검증과 사용자의 실제 기여를 구분한다.
- **P10-R06**. 독립 검토자는 핵심20, 설계·코드15, 테스트15, 정량평가15, 실무10, 온프레미스10, 문서5, 보안5, 포트폴리오5로 평가하고 항목별 근거/감점·목표 90/100을 공개 가능한 범위에서 제시한다. 기업 실데이터·계정·사용자 경로·쿼리 로그·가중치·허가 없는 외부 자산을 배포하지 않는다.

## Dependencies

P09 정확한 head 전체 독립 검토·병합 후 회귀, 대상 플랫폼의 새 격리 설치환경, 실 PostgreSQL과 오프라인 dbt/adapter 의존성·배포 가능 여부, 비공개 저장소 release 권한.

## Implementation Plan

1. README, AGENTS, CHANGELOG, LICENSE, .gitignore, .env.example, Dockerfile·Compose, src·tests 네 종류·benchmarks·scripts·workflows와 docs의 SPEC/ARCHITECTURE/ROADMAP/PROGRESS/REQUIREMENTS_TRACEABILITY/DEPLOYMENT/PORTFOLIO/INTERVIEW/ADR/evaluation/10단계의 실내용을 검토한다.
2. 원격 태그 전에 독립 candidate wheel에서 실제 dbt SQL과 oracle·중단 데모를 재생한다. 하드웨어·품질·성능·실행 기여가 실제 범위를 넘지 않도록 문서와 숫자를 대조한다.
3. 검증된 병합 SHA에서 자산·의존성 체크섬을 만들고 private release를 발행한다. 다운로드한 wheel/소스/오프라인 자산의 이름·내용·파일 수·hash가 원격 metadata와 같은지 확인하고 새 깨끗한 환경에서 인터넷 없이 실제 데모를 재생한다.
4. 미검증 영역과 실패 분모를 숨기지 않고 8개 게이트와 9점수를 별도 채점한다. 실제 Postgres/adapter·dbt 실행식, 최종 raw/독립 SQL/검토 기록이 없는 경우 해당 실물 게이트 통과를 보류한다.

## Deliverables

비공개 태그·GitHub release·설치 및 오프라인 자산·실측 체크섬, 실 dbt/PG 인수·중단·검산 증거, 완전한 운영/이력서·면접·읽기 순서, 전체 추적 및 독립 평가.

## Acceptance Criteria

- **P10-A01**. 모든 R/A/T 및 단계의 head CI·독립 검토·병합 회귀, 8개 필수와 9개 배점 근거·합계·목표 여부가 추적된다.
- **P10-A02**. 원격 tag·검증 SHA와 받은 코드·SQL/자산 일치, 새 오프라인 유효 환경에서 실제 dbt+PG와 oracle·별도 SQL로 정상/실패/재생을 검증한다.
- **P10-A03**. 설명·가이드·구현/SQL·측정값·기여 구분이 사실과 일치하고 고객 SLA, 실제 채용기업의 도입, 클라우드/분산 실적을 추정하지 않는다.

## Test Cases

- **P10-T01** (R01, R02, R06, A01). 전체 요구·인수·시나리오 및 PR 이력을 대조하고 필수 8개와 항목 9개 채점을 독립 검산한다.
- **P10-T02** (R02–R04, R06, A02). 다운로드 자산·체크섬과 태그의 SQL·코드를 검증하고 clean/offline 설치의 import·dbt·adapter·서버 판본을 확인한다.
- **P10-T03** (R03–R05, A02/A03). 새로 설치한 도구에서 실제 dbt 마트를 만들고 늦은 사건·이동/삭제·재생·충돌·중단 복구를 제3 SQL 연결 및 독립 full oracle로 확인한다.
- **P10-T04** (R01, R04–R06, A01/A03). 포트폴리오·1/5분 설명·학습 경로로 코드/SQL/시험을 찾아 실제 벤치마크 성과와 한계/기여를 검증하고 개인 자료 미포함을 확인한다.

## Risk & Mitigation

dbt dependency wheel은 플랫폼별 호환성이 다르다. 로컬 전용 wheelhouse/컨테이너의 태그·판본·해시와 라이선스를 명시하며 다른 플랫폼 지원은 해당 플랫폼에서 직접 실행한 경우에만 주장한다. 릴리스 URL만으로 배포 인수를 대체하지 않는다.

## Verification Report

실제 SQL 포함 clean-install, 다운로드 자산에서 독립 재생 및 8개 필수조건과 별도 배점은 [릴리스 검증](../evaluation/RELEASE.md)에 근거를 연결했다. exact head 독립 검토, 병합 회귀, 원격 다운로드·오프라인 재생·최종 점수는 [PR #10](https://github.com/it0615/martreconcile/pull/10)과 [비공개 릴리스](https://github.com/it0615/martreconcile/releases/tag/v0.1.0)에 남긴다.
