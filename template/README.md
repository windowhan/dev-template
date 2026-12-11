# 새 프로젝트

이 프로젝트를 쓰는 사람과 그 사람이 완료할 수 있는 첫 번째 작업을 여기에 한 문장으로 적으세요.

## 처음 개발할 때

1. [제품 요구사항](docs/product/REQUIREMENTS.md)의 예시를 첫 기능으로 바꾸고, 성공과 실패를 어떻게 관측할지 정합니다.
2. [시스템 구조](ARCHITECTURE.md)에 실제 실행 진입점과 데이터 소유자를 적습니다.
3. 아래 명령으로 문서 링크와 테스트를 확인합니다. 선택한 CLI 예시가 있으면 해당 테스트도 함께 실행합니다.

```sh
python3 ci/run.py
```

검증에는 Python 3.11 이상을 사용합니다. Rust 예시를 포함한 경우 Cargo, rustfmt, Clippy가 필요합니다. [문서 목차](docs/README.md)에서 개발 절차와 운영 기록 양식을 찾을 수 있습니다.

개발은 기본으로 [프로젝트 OMP 설정](.omp/README.md)을 사용합니다. OMP를 설치하고 provider 인증을 마친 환경에서 저장소 루트의 `omp`를 실행하면 공통 규칙과 역할별 agent가 적용됩니다. 모델 설정과 역할 파일도 `python3 ci/run.py`에서 검증합니다.

Git 저장소를 초기화한 뒤에는 작업 시작 전에 기준 브랜치 최신성과 미추적 파일도 확인합니다. 기본 브랜치가 다르면 target을 바꾸세요.

```sh
git fetch origin
python3 ci/check_repository_hygiene.py --target origin/main --workspace
```

[CI 파이프라인](ci/README.md)은 로컬과 GitHub Actions가 공유하는 검사와 실패 조건을 설명합니다.
