# OMP 개발 환경

이 프로젝트는 저장소 루트의 [`.omp/`](../../.omp/) 설정을 기본 개발 환경으로 사용한다. OMP 사용자 설치와 provider 인증은 전역 환경에 두고, 프로젝트에는 공유할 모델 역할·규칙·에이전트만 버전 관리한다.

## 시작과 확인

```sh
omp config list --scope project
omp
```

`config.yml`은 역할별 모델을 고정하므로 provider나 모델을 바꾸면 팀 전체에 영향을 준다. 변경 전 `omp models`로 접근 가능 여부를 확인하고, API 키·토큰·개인 profile은 프로젝트 파일에 기록하지 않는다. 설정 구조는 `python3 ci/check_omp.py`로 검증한다.

## 역할 사용

작업 책임자는 범위 분할, 결과 통합과 최종 검증을 소유한다. 독립적인 하위 작업은 [OMP 역할 목록](../../.omp/README.md)에서 고른다.

- `researcher`, `architect`는 읽기 전용 조사·설계를 맡는다.
- `implementer`, `test-engineer`, `documentation`은 서로 겹치지 않는 파일 범위에서 수정한다.
- `verifier`, `code-reviewer`, `architecture-reviewer`는 구현과 분리된 완료·리뷰 근거를 만든다.

subagent에게는 질문, 허용 파일, 완료 조건과 실행 가능한 검증을 함께 전달한다. 역할이 있다는 이유만으로 모든 작업을 위임하지 않고, 작은 변경은 주 작업자가 직접 처리한다.

## 프로젝트와 사용자 상태의 경계

`.omp/`는 추적한다. OMP의 세션, 인증, 캐시와 개인 설정은 사용자 홈의 `~/.omp/`에 남으며 저장소에 복사하지 않는다. `.omx/`는 OMX 런타임 상태이므로 `.omp/` 프로젝트 설정과 혼동하지 않고 버전 관리하지 않는다.
