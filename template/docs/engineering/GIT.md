# Git 변경과 인계

작업 시작·재개 시 원격 기준을 가져온 뒤 현재 branch와 worktree가 기준 commit을 포함하는지 확인한다.

```sh
git fetch origin
python3 ci/check_repository_hygiene.py --target origin/main --workspace
git status --short --branch
```

프로젝트의 실제 기본 브랜치가 `main`이 아니면 `--target`을 바꾼다. 미추적 파일은 추적하거나 용도가 분명한 ignore 규칙으로 분류한다. ignore 규칙에 걸리는 파일은 강제로 추적하지 않는다. [저장소 위생 검사](../../ci/README.md#저장소-위생-검사)가 실패한다. 다른 worktree까지 정리하는 작업에서만 `--strict-all-worktrees`를 사용한다.

커밋 하나는 독립적으로 이해하고 되돌릴 수 있는 동작 단위를 담는다. 생성물, 비밀값, 실행 로그와 다른 작업자의 변경을 섞지 않는다. 커밋 또는 PR 설명에는 이유, 사용자 관측 변화, 실행한 검증과 남은 위험을 적는다. CI는 로컬과 같은 `python3 ci/run.py`를 실행해야 한다.

인계할 때는 현재 branch와 commit, 변경 파일, 마지막으로 통과한 명령, 실패 또는 미검증 항목, 다음 안전한 작업을 남긴다. 대화 요약만으로 상태를 전달하지 않고 코드·계획·로그 등 다시 확인할 정본의 경로를 연결한다.
