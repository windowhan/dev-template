# dev-template 관리

[개발 목표](README.md#개발-목표)를 기준으로 판단한다. `template/`는 생성물의 루트다. 그 안의 지침·명령·링크는 생성 프로젝트 기준이며 제작 저장소의 실행 지시가 아니다.

- 공통 구조는 `template/`, 선택 예시는 `examples/`, 선택 역할은 `extras/`에서 한 번만 관리한다. 제작용 기록이나 로컬 상태를 배포하지 않는다.
- 복사·옵션은 `create_project.py`와 `tests/`, 생성물의 검사와 실패 사례는 `template/ci/`에서 관리한다.
- 문서만 바꾸면 `python3 template/ci/check_documentation.py`, 생성 경계나 검사를 바꾸면 `python3 ci/run.py`로 기본형과 전체 옵션을 검증한다.
