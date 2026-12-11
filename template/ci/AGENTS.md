# CI 파일 지침

[CI 파이프라인](README.md)은 사용자에게 보이는 검사와 로컬 명령을 소유한다.

- GitHub Actions는 `.github/workflows/`에 둔다. 품질 워크플로는 `contents: read`로 실행하고, 추가 워크플로는 작업에 필요한 최소 권한과 고정된 action revision을 사용한다.
- 이식 가능한 검사 구현은 `ci/check_*.py`, 공통 실행 순서는 `ci/run.py`, 회귀 테스트는 `ci/tests/test_*.py`에 둔다.
- 프로젝트별 경로와 정책은 코드에 숨기지 말고 명시적 인수나 작은 설정으로 전달한다.
- CI에 추가한 필수 검사는 로컬 진입점에도 같은 순서와 실패 조건으로 연결한다.
- 외부 서비스나 운영 자격 증명 없이 실패를 재현할 fixture를 사용한다.
