# 문서 관리 지침

## 문서 위치

문서를 쓰기 전에 독자가 얻을 답을 한 문장으로 정한다. 같은 질문을 담당하는 원문이 있으면 새 파일을 만들지 않고 갱신한다.

| 질문의 성격 | 위치 |
|---|---|
| 제품 동작·정책·불변조건 | `docs/product/` |
| 현재 코드 구조·개발·검증 방법 | `ARCHITECTURE.md`, `docs/engineering/` |
| 실행 권한·배포·복구 | `docs/operations/` |
| 선택한 대안과 결정 이유 | `docs/decisions/` |
| 진행 중인 범위·단계·완료 조건 | `docs/plans/active/` |
| 끝난 시도의 당시 근거와 제한 | `docs/plans/completed/` |

새 문서를 추가하면 [문서 목차](README.md)에 연결하고 아래 `문서별 용도` 색인에 한 번 기록한다. 임시 조사 결과나 실행 로그를 현재 계약처럼 서술하지 않는다.

## 작성 기준

- 확인한 사실, 합의한 요구사항, 제안, 추정을 구분한다.
- 코드나 명령을 인용하면 실제 경로와 확인 시점을 적는다.
- 성공 결과와 함께 실패·부분 성공·미검증 범위를 기록한다.
- 비밀값, 개인정보, 운영 데이터 원문은 예시로 복사하지 않는다.
- 경로 이동 뒤 상대 링크와 목차를 검사한다.

진행 기록이 끝나면 완료 문서로 이동하되, 그 사실만으로 제품 기능이 완성됐다고 표현하지 않는다.

## 문서별 용도

| 파일 경로 | 용도 |
|---|---|
| `ARCHITECTURE.md` | 시스템 구성 요소, 실행 경로와 데이터 소유권을 설명한다. |
| `docs/AGENTS.md` | 문서 배치, 작성 기준과 전체 담당 문서 색인을 소유한다. |
| `docs/README.md` | 현재 문서를 질문별로 찾는 탐색 지도다. |
| `docs/decisions/README.md` | 장기 설계 선택과 대안 비교 양식을 제공한다. |
| `docs/engineering/DEVELOPMENT.md` | 조사부터 리뷰까지의 전체 변경 흐름과 파일 배치를 정한다. |
| `docs/engineering/GIT.md` | worktree 최신성, 커밋과 인계 기준을 정한다. |
| `docs/engineering/OMP.md` | OMP 프로젝트 설정, 역할 사용과 사용자 상태 경계를 정한다. |
| `docs/engineering/PLANS.md` | 구현 범위, 단위, 완료와 재개 기준을 정한다. |
| `docs/engineering/QUALITY.md` | 책임 경계, 데이터 정본과 과잉 구현 방지 기준을 정한다. |
| `docs/engineering/RESEARCH.md` | 현재 동작과 실패를 근거로 조사하는 방법을 정한다. |
| `docs/engineering/REVIEW.md` | 변경 위험에 따른 독립 리뷰와 지적 처리 기준을 정한다. |
| `docs/engineering/TESTING.md` | 독립 기대값, 검사 범위·순서와 결과 기록을 정한다. |
| `docs/operations/RUNBOOK.md` | 배포·관측·복구 순서와 실행 기록 양식을 제공한다. |
| `docs/operations/SAFETY.md` | 로컬·공유·운영 환경과 외부 부작용의 권한 경계를 정한다. |
| `docs/plans/AGENTS.md` | active·completed 계획의 상태와 완료 판정 규칙을 정한다. |
| `docs/plans/active/README.md` | 진행 중 계획의 범위·단계·근거·재개 양식을 제공한다. |
| `docs/plans/completed/README.md` | 끝난 계획의 근거·제한·후속 작업 보존 기준을 정한다. |
| `docs/product/REQUIREMENTS.md` | 관측 가능한 제품 동작과 불변조건의 원문이다. |
