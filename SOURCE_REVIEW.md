# resell-hub에서 가져온 개발 관례

최신 개선 기준은 2026-12-13의 `codex/v2-core-flow` 브랜치, 커밋 `a8a303886ff859c3005d95619ea195b64ceea225`이다. 직전 기준인 2026-12-11의 `6b1ea0c4208b3e92d0d2a7df262153d8d3ccc549` 이후 `ci/`와 `.github/`는 바뀌지 않았고, 이번에는 그때 제외한 CI 파이프라인을 다시 검토했다. 기존 템플릿을 만들 때 사용한 2026-11-30 `codex/centralize-implementation-docs`의 `efd3e7ce3d711fde628156bc3f8735fa493a0ab1`도 원래 채택 근거로 보존한다. 최신 기준은 GitHub 원격에서 별도 임시 clone으로 확인했으며 제품 코드나 운영 자료를 이 저장소에 복사하지 않았다.

검토 단위는 기준 커밋의 최상위 디렉터리 전체와 재사용 후보의 구현·테스트다. 실데이터와 운영 계정 자료는 경로와 용도로 분류했다. 제품 전체의 코드 감사나 과거 모든 브랜치의 동작 검증은 이번 검토 범위 밖이다.

| 원본에서 확인한 위치 | 템플릿에 반영한 판단 |
|---|---|
| `AGENTS.md`, `ARCHITECTURE.md`, `docs/engineering/{DEVELOPMENT,RESEARCH,PLANS,QUALITY,TESTING,REVIEW,GIT}.md` | 루트는 작업의 진입점을 안내하고 조사→계획→구현→검증→리뷰의 기준은 담당 문서가 소유한다. 특정 벤더·계정·포트 규칙은 프로젝트에서 채우도록 했다. |
| `docs/product/`, `docs/decisions/`, `docs/plans/{active,completed}/`, `docs/operations/`, `specs/`, `.specify/` | 요구사항과 테스트의 대응, 설계 결정과 운영 복구, 진행 중 계획과 완료 기록을 양식으로 옮겼다. 원본의 문서 중앙화 변경을 따라 예전 명세·헌장에 같은 규칙을 중복 작성하는 관례는 생략했다. |
| `ci/base/`, `ci/docs/`, `ci/layout/`, `ci/tests/`, `.github/workflows/{docs,layout}.yml` | 상대 링크뿐 아니라 문서 도달성·담당 색인, CI 배치, 임시 디렉터리 회귀 테스트, CI 읽기 권한과 로컬/CI 명령 공유를 일반화했다. 제품별 문서 경로와 Rust 모듈 정책은 제외했다. |
| `ci/base/check_repository_hygiene.py`, `docs/engineering/GIT.md` | fetch 뒤 기준 commit 포함 여부, 독립 worktree 판별, 비무시 미추적 파일과 선택적 전체 worktree 검사를 의존성 없는 도구로 축소해 채택했다. 특정 로컬 경로와 고정 target 브랜치는 인수로 바꿨다. |
| `docs/plans/AGENTS.md`, `docs/plans/active/*.md` | 승인 범위·제외 범위·근거·검증·완료 조건뿐 아니라 재개 정본과 다음 안전한 작업을 남기는 계약을 계획 양식에 반영했다. 제품별 active 계획은 가져오지 않았다. |
| `ci/rust_project/check_file_size.py`, `ci/rust_project/file_size.toml` | 코드 파일의 줄 수 상한과 파일별 예외 상한을 채택했다. Rust 소스만 보던 대상을 주석 검사가 읽는 모든 코드 파일로 넓혔다. 새 프로젝트에는 기존 대형 파일이 없으므로 기준선 생성 명령과 기존 파일용 별도 상한은 옮기지 않았다. |
| `ci/layout/policy.toml`의 `forbidden_tracked_paths` | 추적하면 안 되는 경로를 막는 검사를 채택했다. 금지 목록을 따로 두지 않고 저장소의 `.gitignore`에 걸리는 추적 파일을 찾는다. |
| `ci/{docs,layout,rust_project}/policy.toml`, `ci/docs/policy.py` | 프로젝트마다 다른 값을 검사기 코드에서 분리하고, 모르는 키와 형식이 다른 값을 거부하는 방식을 채택했다. 파이프라인별 파일 대신 `ci/policy.toml` 하나를 표로 나눴다. 비교 기준 커밋의 정책을 읽는 `ci/base/revision_policy.py`는 옮기지 않았다. |
| `ci/docs/check_documentation.py`의 본문 순환·지침 문구 검사, `ci/layout/policy.toml`의 `allowed_guidance_files`·`forbid_new_files`, `ci/layout/check_ci_readme.py` | 채택하지 않았다. 본문 순환 검사는 템플릿 문서의 링크 구조를 먼저 한 방향으로 고쳐야 한다. 지침의 필수·금지 문구와 `AGENTS.md` 허용 위치는 프로젝트가 정할 내용이 있어야 의미가 있다. README 표 대조는 YAML을 읽는 데 Ruby가 필요하다. |
| `ci/rust_project/{check_dependencies,report_dependencies}.py`, `scripts/merge_checked.py`, `.github/workflows/merge-checked.yml` | 채택하지 않았다. 모듈 의존 방향 검사는 Rust 전용이고 tree-sitter 설치가 필요하다. 검사 통과 후 병합은 쓰기 권한 워크플로와 필수 검사 목록을 프로젝트가 정할 때 도입할 항목이다. 이전 기준의 `ci/v2_architecture/`, `ci/option_matching/`은 현재 기준에 없다. |
| `v1/src/{main,lib}.rs`, `v2/runtime/src/bin/`, `log-relay/src/config.rs`, `src/resell_hub/`, `v2/migration.py` | 명령 진입점과 핵심 로직 분리, 명시적인 설정 오류, 외부 서비스 없이 실패를 재현하는 방식을 Rust·Python 예제로 구현했다. 원본의 거래·수집 코드는 제품 고유 구현이다. |
| 미커밋 `v2/runtime/src/{source_flows,source_parallel,trading}/`, `scripts/v2/` | 기능별 책임과 테스트가 함께 이동하는 변경을 검토했다. 병렬 수집기 전체를 옮길 필요 없이 어댑터를 가짜 구현으로 교체하는 지점을 Python 예시에 담았다. |
| `scripts/{capture_test_inventory,verify_refactor}.py`, `scripts/tests/` | 대형 리팩터링에서 입력과 기준 결과를 고정하고 재실행하는 절차를 테스트 문서에 반영했다. Rust 전용 검증기, 이전 경로 대응표, 특정 OS의 샌드박스는 기본 도구로 배포하지 않는다. |
| 로컬 `.codex/agents/*.toml`, `.codex/config.toml`, `.agents/skills/` | Codex 전용 역할 정의와 설정은 배포하지 않는다. 같은 이름의 역할 8개는 아래 OMP agent로 제공한다. |
| `.omp/{config.yml,RULES.md,agents/*.md,rules/*.md}` | OMP를 기본 개발 환경으로 사용하도록 역할별 모델, 언어 중립 고정 규칙과 8개 agent를 기본 생성물로 채택했다. 원본의 제품·경로·운영 포트 규칙과 Rust 전용 TTSR은 제외했고 OMP 내장 규칙을 사용한다. |
| `config/`, `proxy-config/`, `.gitignore`, `deploy/`, `migrations/` | 공개 예제 설정과 로컬 설정을 구분하고 운영 절차에는 확인·복구 방법을 적는다. 실제 연결 정보, launchd 작업, 제품 DB 스키마는 생성 대상에서 제외했다. |
| `data/`, `eql/`, `var/`, `vendor/`, `pyproject.toml`, `uv.lock` | 보존 자료, 업체별 연동·실행 결과, 벤더 코드와 원본 의존성 고정 파일은 참조 worktree에 둔다. 예시는 합성 입력과 언어 표준 라이브러리로 검증할 수 있다. |

생성 결과를 확인하려면 새 폴더에서 `python3 ci/run.py`를 실행한다. 템플릿 저장소 전체는 루트의 같은 명령으로 기본형과 모든 선택형 생성 결과를 검증한다. 원본의 운영 작업이나 외부 서비스 접속은 필요하지 않다.
