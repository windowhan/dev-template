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

저장소 루트에서 `omp`를 시작합니다. [주 작업자 지침](AGENTS.md)은 작업을 나누는 기준이며 [OMP 개발 환경](docs/engineering/OMP.md)은 어떤 지침이 누구에게 전달되는지 설명합니다. 새 코드 영역을 만들 때는 [경로별 문서 기준](ci/README.md#문서-검사)에 맞춰 그 영역의 `AGENTS.md`를 함께 작성합니다.

Git 저장소를 초기화한 뒤에는 작업 시작 전에 기준 브랜치 최신성과 미추적 파일도 확인합니다. 기본 브랜치가 다르면 target을 바꾸세요.

```sh
git fetch origin
python3 ci/check_repository_hygiene.py --target origin/main --workspace
```

첫 커밋 이후에는 [계획 검사](ci/README.md#계획-검사)가 바뀐 파일이 승인된 계획 항목의 변경 범위 안에 있는지 확인하고, 범위 밖이면 사유를 요구합니다. [문서 영향 검사](ci/README.md#문서-영향-검사)는 변경한 코드의 담당 문서 갱신 또는 범위별 면제 근거를 요구합니다. 서술과 동작이 실제로 맞는지는 [문서 의미 리뷰](ci/README.md#문서-의미-리뷰)가 독립 리뷰어로 판정하며, 인용이 검증된 모순만 차단합니다. 아키텍처를 바꾸기 전에는 [결정 기록](docs/decisions/README.md)의 승인·대체 절차를 확인하세요.
