# dev-template 관리

[개발 목표](README.md#개발-목표)를 기준으로 판단한다. `template/`는 생성물의 루트다. 그 안의 지침·명령·링크는 생성 프로젝트 기준이며 제작 저장소의 실행 지시가 아니다.

- 공통 구조는 `template/`, 선택 예시는 `examples/`에서 한 번만 관리한다. 제작용 기록이나 로컬 상태를 배포하지 않는다.
- 복사·옵션은 `create_project.py`와 `tests/`, 생성물의 검사와 실패 사례는 `template/ci/`에서 관리한다.
- 생성물의 구조나 검사 동작을 바꾸면 [README](README.md)의 구조와 특성 절도 같은 변경에서 고친다.
- 문서만 바꾸면 `python3 template/ci/check_documentation.py`, 생성 경계나 검사를 바꾸면 `python3 ci/run.py`로 기본형과 전체 옵션을 검증한다.
- 이 저장소의 코드에도 [주석 검사](template/ci/README.md#주석-검사)와 [파일 크기 검사](template/ci/README.md#파일-크기-검사)를 적용한다. 설명은 주석이나 docstring 대신 담당 문서에 적고, 코드에는 근거 URL이 있는 주석만 둔다.
