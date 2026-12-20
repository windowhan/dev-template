# dev-template

## 개발 목표

OMP에서 **필요한 지침은 빠뜨리지 않고, 같은 설명은 한 번만 관리하며, 작업과 무관한 문서는 읽지 않는** 프로젝트를 만듭니다. 기본형과 선택형 예제 모두 같은 문서 검사를 로컬과 GitHub Actions에서 통과해야 합니다.

- 매 요청에 남는 [공통 규칙](template/.omp/RULES.md)과 주 작업자의 [시작 지침](template/AGENTS.md)을 분리합니다.
- 경로별 `AGENTS.md`에는 그 영역의 차이만 둡니다. [문서 목차](template/docs/README.md)에서 현재 계약을 찾고, 과거 기록은 해당 작업을 추적할 때만 엽니다.
- 지침 누락·중복, 자동 삽입, 분량 초과, 문서 색인과 링크 오류는 [문서 검사](template/ci/README.md)에서 실패합니다. 실제 OMP 로딩과 위임 방식은 [OMP 개발 환경](template/docs/engineering/OMP.md)에 정리했습니다.
- 개발 중에도 Git 변경별로 [담당 문서 갱신 또는 면제 사유](template/ci/README.md#문서-영향-검사)를 요구합니다. 아키텍처를 바꾸면 [ADR](template/docs/decisions/README.md)을 새로 승인하거나 새 결정이 아닌 이유를 남깁니다.
- 서술과 동작이 실제로 맞는지는 저장소에 접근할 수 없는 독립 리뷰어가 [문서 의미 리뷰](template/ci/README.md#문서-의미-리뷰)로 판정합니다. 인용이 검증된 모순만 차단하고 나머지는 경고로 남깁니다.

## 새 프로젝트 만들기

Python 3.11 이상으로 이 폴더에서 실행하세요. 대상의 상위 폴더가 있어야 하며, 이미 존재하는 경로를 지정하면 생성을 중단합니다.

```sh
python3 create_project.py ../my-project
cd ../my-project
python3 ci/run.py
```

Rust CLI와 프로젝트 전용 Codex 역할을 함께 쓰는 예입니다.

```sh
python3 create_project.py ../my-tool --starter rust-cli --codex-agents
```

| 선택 | 생성되는 내용 |
|---|---|
| 기본 | 프로젝트 README, 작업 지침, 문서 양식, OMP 설정, 문서 검사기와 CI |
| `--starter rust-cli` | UTF-8 파일이나 표준입력의 줄·단어·바이트 수를 세는 Cargo 패키지. 바이너리와 테스트가 같은 진입점을 사용합니다. |
| `--starter python-cli` | TOML 설정을 읽고 텍스트를 JSONL로 변환하는 CLI. 표준입출력과 파일 어댑터, 설정 오류와 출력 실패를 다루는 예시를 포함합니다. |
| `--codex-agents` | 설계·구현·테스트·리뷰·문서화 등을 맡길 수 있는 역할 8개를 `.codex/agents/`에 배치합니다. |

기본 생성물에는 OMP의 `.omp/config.yml`, 공통 규칙과 역할별 agent 9개가 항상 포함됩니다. 이후 개발은 생성된 저장소 루트에서 `omp`를 실행해 시작할 수 있습니다. `--codex-agents`는 Codex native agent 파일도 함께 필요한 경우에만 추가합니다.

두 언어를 함께 쓰려면 `--starter`를 두 번 지정하세요. 생성된 폴더의 README에서 예시별 실행법을 찾을 수 있습니다. 첫 기능을 정하면 요구사항 예시를 바꾸고 `ARCHITECTURE.md`에 실제 실행 경로를 적으세요.

## 템플릿 관리

공통 파일은 [template](template/), 실행 예시는 [examples](examples/), 선택형 역할 정의는 [extras](extras/)에서 관리합니다. 생성기는 이 경로의 배포용 파일을 읽으므로 새 프로젝트는 독립적으로 옮겨 사용할 수 있습니다.

템플릿 제작에 사용한 `resell-hub/`는 로컬 전용 Git worktree입니다. GitHub에서 이 저장소를 클론하면 원본 없이도 프로젝트를 생성할 수 있습니다. 기준 커밋, 미커밋 작업에서 가져온 부분, 영역별 채택 근거는 [원본 검토 기록](SOURCE_REVIEW.md)에 있습니다.

템플릿 자체의 생성기와 모든 선택 조합을 확인하려면 저장소 루트에서 실행합니다. GitHub Actions도 같은 명령을 사용합니다.

```sh
python3 ci/run.py
```
