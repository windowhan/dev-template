# CI 파이프라인

로컬과 GitHub Actions의 품질 워크플로(`quality.yml`)는 모두 `python3 ci/run.py`를 실행한다. 배포 등 별도 워크플로에서는 목적에 맞게 명령과 권한을 정한다. 품질 검사는 저장소 위생, OMP 모델·규칙·역할, 문서 도달성·색인·링크, CI 배치, 검사기 회귀 테스트와 선택한 스타터의 언어별 검사를 순서대로 수행한다.

| 검사 | 로컬 구현 | Actions |
|---|---|---|
| 프로젝트 품질 | `ci/run.py` | `.github/workflows/quality.yml` |

Git 최신성까지 확인하려면 먼저 원격을 가져온 뒤 별도로 실행한다.

```sh
git fetch origin
python3 ci/check_repository_hygiene.py --target origin/main --workspace
python3 ci/run.py
```

기본 브랜치 이름은 프로젝트에 맞게 바꾼다. 검사 구현이나 워크플로를 바꾸면 이 표와 `ci/tests/`의 실패 사례도 함께 갱신한다.
