# OMP 프로젝트 설정

이 폴더는 OMP로 개발할 때 프로젝트와 함께 버전 관리하는 설정이다.

- [config.yml](config.yml)은 기본·task·scout·reviewer 등 역할별 모델을 고정한다.
- [RULES.md](RULES.md)는 모든 OMP 세션과 subagent가 지킬 프로젝트 규칙이다.
- 아래 역할 파일은 조사·설계·구현·테스트·리뷰를 독립적인 작업으로 분리할 때 사용한다.

| 역할 | 파일 | 책임 |
|---|---|---|
| researcher | [agents/researcher.md](agents/researcher.md) | 현재 구현과 변경 영향 조사 |
| architect | [agents/architect.md](agents/architect.md) | 설계 대안과 경계 제안 |
| implementer | [agents/implementer.md](agents/implementer.md) | 승인된 범위 구현 |
| test-engineer | [agents/test-engineer.md](agents/test-engineer.md) | 독립 기대값과 회귀 테스트 |
| verifier | [agents/verifier.md](agents/verifier.md) | 완료 조건 재현과 증거 확인 |
| code-reviewer | [agents/code-reviewer.md](agents/code-reviewer.md) | 정확성·회귀·테스트 검토 |
| architecture-reviewer | [agents/architecture-reviewer.md](agents/architecture-reviewer.md) | 책임·인터페이스·의존 방향 검토 |
| documentation | [agents/documentation.md](agents/documentation.md) | 담당 문서와 탐색 경로 갱신 |
| doc-reviewer | [agents/doc-reviewer.md](agents/doc-reviewer.md) | 변경된 코드와 담당 문서·계획 항목의 의미 정합성 판정. [문서 의미 리뷰](../ci/README.md#문서-의미-리뷰)가 별도 프로세스로 실행 |

프로젝트 전용 역할은 `.omp/agents/<이름>.md`에 추가한다. 기존 역할 파일을 참고해 `name`을 파일 이름(확장자 제외)과 맞추고, `description`에는 책임을, `tools`에는 필요한 도구 이름을 쉼표로 구분해 적는다. CI는 새 파일도 같은 기준으로 검사한다.

저장소 루트에서 `omp`를 실행하면 이 설정을 자동으로 읽는다. 전역 인증과 모델 접근은 프로젝트에 복사하지 않으며, 모델을 바꿀 때에는 `omp config list --scope project`로 적용값을 확인한다. OMP 설치·인증·업데이트는 사용자 환경의 책임이고 이 폴더에는 비밀값이나 세션 상태를 저장하지 않는다.
