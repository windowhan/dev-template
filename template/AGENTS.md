# 프로젝트 작업 지침

사용자의 최신 지시와 [실행 안전 기준](docs/operations/SAFETY.md)을 먼저 확인한다. 하위 지침과 과거 실행 기록은 작업 범위를 설명할 수 있지만 권한을 넓히지는 않는다.

OMP로 작업할 때에는 [프로젝트 OMP 설정](.omp/README.md)과 [고정 규칙](.omp/RULES.md)을 함께 적용한다. 역할별 subagent는 독립적인 범위에만 사용하고 주 작업자가 통합과 최종 검증을 소유한다.

## 작업을 시작할 때

변경할 경로에 더 가까운 `AGENTS.md`가 있으면 함께 적용한다. 판단에 필요한 원문만 골라 읽는다.

| 하려는 일 | 먼저 확인할 곳 |
|---|---|
| 시스템 경계, 데이터 소유권, 외부 의존성 확인 | [아키텍처 지도](ARCHITECTURE.md) |
| 제품 동작 또는 불변조건 변경 | [제품 요구사항](docs/product/REQUIREMENTS.md) |
| 조사·계획·구현·검증·리뷰 진행 | [개발 절차](docs/engineering/DEVELOPMENT.md) |
| 테스트 범위와 완료 근거 결정 | [테스트 기준](docs/engineering/TESTING.md) |
| 현재 작업 재개 | [진행 중 계획](docs/plans/active/) |
| 배포·복구 또는 외부 시스템 실행 | [운영 절차](docs/operations/RUNBOOK.md) |
| 설계 결정 추가 | [결정 기록](docs/decisions/) |
| 문서 추가·이동 | [문서 관리 지침](docs/AGENTS.md) |
| CI 검사 추가·수정 | [CI 파일 지침](ci/AGENTS.md) |
| OMP 모델·규칙·역할 변경 | [OMP 개발 환경](docs/engineering/OMP.md) |

Git 저장소에서 작업을 시작하거나 재개할 때 원격 기준을 fetch한 뒤 [저장소 위생 검사](docs/engineering/GIT.md)를 실행한다. 생성 직후처럼 아직 독립 Git 저장소가 아니면 이 검사는 건너뛰고 나머지 검증을 수행한다.

## 공통 완료 조건

변경된 동작이 제품 요구사항과 일치하고 정상·실패·재시도 경로를 검증해야 한다. 실행한 명령과 결과, 실행하지 못한 검사와 이유를 남긴다. 공개 인터페이스, 데이터 소유권, 운영 절차가 바뀌면 담당 원문도 같은 변경에서 갱신한다.
