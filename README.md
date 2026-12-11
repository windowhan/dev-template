# dev-template

다른 프로젝트를 시작할 때 쓰는 개발 템플릿입니다. 기본형에는 OMP 프로젝트 설정, 요구사항·아키텍처·테스트·운영 문서와 로컬에서 재현할 수 있는 GitHub Actions 검사가 들어 있습니다. 실행 예시와 추가 Codex 역할은 프로젝트마다 선택합니다.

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
| 기본 | 프로젝트 README, 작업 지침, 문서 양식, 문서 링크 검사기와 CI |
| `--starter rust-cli` | UTF-8 파일이나 표준입력의 줄·단어·바이트 수를 세는 Cargo 패키지. 바이너리와 테스트가 같은 진입점을 사용합니다. |
| `--starter python-cli` | TOML 설정을 읽고 텍스트를 JSONL로 변환하는 CLI. 표준입출력과 파일 어댑터, 설정 오류와 출력 실패를 다루는 예시를 포함합니다. |
| `--codex-agents` | 설계·구현·테스트·리뷰·문서화 등을 맡길 수 있는 역할 8개를 `.codex/agents/`에 배치합니다. |

기본 생성물에는 OMP의 `.omp/config.yml`, 공통 규칙과 역할별 agent 8개가 항상 포함됩니다. 이후 개발은 생성된 저장소 루트에서 `omp`를 실행해 시작할 수 있습니다. `--codex-agents`는 Codex native agent 파일도 함께 필요한 경우에만 추가합니다.

두 언어를 함께 쓰려면 `--starter`를 두 번 지정하세요. 생성된 폴더의 README에서 예시별 실행법을 찾을 수 있습니다. 첫 기능을 정하면 요구사항 예시를 바꾸고 `ARCHITECTURE.md`에 실제 실행 경로를 적으세요.

## 템플릿 관리

공통 파일은 [template](template/), 실행 예시는 [examples](examples/), 선택형 역할 정의는 [extras](extras/)에서 관리합니다. 생성기는 이 경로의 배포용 파일을 읽으므로 새 프로젝트는 독립적으로 옮겨 사용할 수 있습니다.

템플릿 제작에 사용한 `resell-hub/`는 로컬 전용 Git worktree입니다. GitHub에서 이 저장소를 클론하면 원본 없이도 프로젝트를 생성할 수 있습니다. 기준 커밋, 미커밋 작업에서 가져온 부분, 영역별 채택 근거는 [원본 검토 기록](SOURCE_REVIEW.md)에 있습니다.

템플릿 자체의 생성기와 모든 선택 조합을 확인하려면 저장소 루트에서 실행합니다. GitHub Actions도 같은 명령을 사용합니다.

```sh
python3 ci/run.py
```
