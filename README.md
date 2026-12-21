# dev-template

코딩 에이전트 CLI인 OMP로 개발할 새 프로젝트의 뼈대를 만드는 생성기입니다. 생성된 프로젝트는 에이전트에게 줄 지침, 문서 양식, 그 둘을 강제하는 검사와 GitHub Actions 워크플로를 갖추고, 이 저장소 없이 독립적으로 동작합니다.

## 개발 목표

OMP에서 **필요한 지침은 빠뜨리지 않고, 같은 설명은 한 번만 관리하며, 작업과 무관한 문서는 읽지 않는** 프로젝트를 만듭니다. 문서화는 권고로 두지 않고 검사로 강제합니다. 기본형과 선택형 예제 모두 같은 검사를 로컬과 GitHub Actions에서 통과해야 합니다.

이 목표를 생성물에서 어떻게 구현했는지는 [생성되는 프로젝트의 특성](#생성되는-프로젝트의-특성)에 적었습니다.

## 새 프로젝트 만들기

Python 3.11 이상으로 이 폴더에서 실행하세요. 대상의 상위 폴더가 있어야 하며, 이미 존재하는 경로를 지정하면 생성을 중단합니다.

```sh
python3 create_project.py ../my-project
cd ../my-project
python3 ci/run.py
```

실행 예시가 필요하면 `--starter`를 지정합니다. 두 언어를 함께 쓰려면 두 번 지정하세요.

```sh
python3 create_project.py ../my-tool --starter python-cli --starter rust-cli
```

| 선택 | 생성되는 내용 |
|---|---|
| 기본 | 프로젝트 README, 지침, 문서 양식, OMP 설정, 검사기와 워크플로 |
| `--starter python-cli` | TOML 설정을 읽고 텍스트를 JSONL로 변환하는 CLI. 표준입출력과 파일 어댑터, 설정 오류와 출력 실패를 다루는 예시를 포함합니다. |
| `--starter rust-cli` | UTF-8 파일이나 표준입력의 줄·단어·바이트 수를 세는 Cargo 패키지. 바이너리와 테스트가 같은 진입점을 사용합니다. |

생성기는 `template/` 전체와 선택한 `examples/<이름>/`을 복사한 뒤 README 제목을 대상 폴더 이름으로 바꾸고, 스타터를 골랐으면 실행 방법 링크를 덧붙입니다. `.env`, 캐시, 빌드 산출물, `var/`, 심볼릭 링크 같은 로컬 파일은 복사하지 않습니다. 도중에 실패하면 만들던 폴더를 지웁니다.

### 생성한 뒤 할 일

1. README 첫 문장과 [제품 요구사항](template/docs/product/REQUIREMENTS.md), [시스템 구조](template/ARCHITECTURE.md)의 예시를 실제 내용으로 바꿉니다.
2. `git init`으로 저장소를 만들고 첫 커밋을 남깁니다. 그 뒤부터 문서 영향 검사가 변경을 비교합니다.
3. GitHub에 올리면 품질 워크플로가 push와 PR마다 실행됩니다. 문서 의미 리뷰를 쓰려면 저장소 secret `OPENROUTER_API_KEY`를 등록합니다. 실패한 검사가 병합을 막게 하려면 저장소 설정에서 두 작업을 필수 상태 검사로 지정합니다.
4. 저장소 루트에서 `omp`를 실행해 개발을 시작합니다.

## 생성되는 프로젝트의 구조

```text
my-project/
├── README.md                 프로젝트 소개와 첫 개발 순서
├── AGENTS.md                 주 작업자가 시작할 때 받는 지침
├── ARCHITECTURE.md           시스템 흐름, 코드와 데이터의 소유권, 실패 경계를 적는 양식
├── .gitignore
├── .omp/
│   ├── RULES.md              모든 에이전트가 매 요청 받는 고정 규칙
│   ├── config.yml            역할별 모델
│   ├── README.md             역할 목록과 설정 방법
│   └── agents/               역할 정의 9개
├── .github/workflows/
│   ├── quality.yml           push와 PR마다 ci/run.py 실행
│   └── doc-review.yml        PR마다 문서 의미 리뷰 실행
├── ci/
│   ├── AGENTS.md             CI 파일을 고칠 때의 지침
│   ├── README.md             검사별 기준과 실패 조건
│   ├── run.py                로컬과 Actions의 공통 진입점
│   ├── policy.toml           프로젝트마다 다른 검사 값
│   ├── check_*.py            검사 9개
│   ├── change_set.py         Git 비교와 파일 목록
│   ├── policy.py             정책 파일 읽기
│   ├── review_docs.py        문서 의미 리뷰
│   └── tests/                검사기의 회귀 테스트
├── docs/
│   ├── AGENTS.md             문서를 고칠 때의 지침
│   ├── README.md             질문별 문서 목차
│   ├── product/              REQUIREMENTS
│   ├── engineering/          DEVELOPMENT, RESEARCH, PLANS, QUALITY, TESTING, REVIEW, GIT, OMP
│   ├── operations/           SAFETY, RUNBOOK
│   ├── decisions/            ADR 양식과 목록
│   └── plans/                AGENTS.md, active/, completed/
└── examples/                 --starter를 지정했을 때만 생성
    ├── python-cli/           AGENTS.md, README.md, src/, tests/
    └── rust-cli/             AGENTS.md, README.md, src/, tests/
```

문서는 현재 계약과 작업별 기록으로 나뉩니다. `ARCHITECTURE.md`와 `docs/product/`, `docs/engineering/`, `docs/operations/`는 지금 유효한 요구사항, 설계, 절차입니다. `docs/decisions/`와 `docs/plans/`는 결정과 작업의 기록입니다. 처음에는 양식과 예시가 들어 있으며 프로젝트에 맞게 채웁니다. 각 문서가 답하는 질문은 [문서 목차](template/docs/README.md)에 있습니다.

## 생성되는 프로젝트의 특성

### 지침을 전달 범위에 따라 나눕니다

에이전트가 받는 지침을 누구에게 언제 전달되는지에 따라 나눕니다. 넓게 전달되는 파일일수록 짧게 유지합니다.

| 파일 | 받는 대상과 시점 | 담는 내용 |
|---|---|---|
| [`.omp/RULES.md`](template/.omp/RULES.md) | 주 세션과 모든 하위 에이전트, 매 요청 | 어느 작업에나 적용되는 최소 규칙 |
| 루트 [`AGENTS.md`](template/AGENTS.md) | 주 세션, 시작할 때 | 작업을 나누고 위임하고 검증하는 기준 |
| 경로별 `AGENTS.md` | 그 경로를 편집하는 작업자 | 그 영역에만 있는 제약과 검증 방법 |
| `.omp/agents/*.md` | 그 역할로 실행된 하위 에이전트 | 역할의 책임과 쓸 수 있는 도구 |
| `docs/README.md`가 가리키는 문서 | 필요한 작업자가 찾아 읽음 | 요구사항, 설계, 절차 |

- 하위 에이전트는 `AGENTS.md`를 자동으로 물려받지 않고 고정 규칙만 받습니다. 그래서 주 작업자가 위임할 때 질문, 담당 경로, 읽을 문서의 위치, 완료 조건을 직접 넘기고 대화 전체는 넘기지 않습니다.
- 경로별 `AGENTS.md`에는 상위 지침과 다른 점만 적습니다.
- 문서 목차는 문서마다 답하는 질문을 적은 색인입니다. 담당 문서를 모를 때만 목차를 보고, 링크를 따라가며 전부 읽지 않습니다.
- 결정과 계획의 기록은 현재 계약과 따로 두고, 그 결정이나 작업을 지정했을 때만 엽니다.
- 다른 문서는 Markdown 링크로만 연결합니다. `@경로`로 본문을 자동 삽입하면 읽을지 고를 수 없으므로 금지합니다.

OMP가 각 파일을 누구에게 전달하는지는 [OMP 개발 환경](template/docs/engineering/OMP.md)에 정리했습니다.

### 문서 구조를 검사로 강제합니다

`ci/check_documentation.py`는 다음 중 하나라도 어긋나면 실패합니다. 기준은 [문서 검사](template/ci/README.md#문서-검사)에 있습니다.

- **필수 문서**: README, `ARCHITECTURE.md`, 고정 규칙, 루트·`ci/`·`docs/`·`docs/plans/`의 `AGENTS.md`, 문서 목차, 요구사항, 안전 기준, 운영 절차, 결정과 계획 기록의 색인이 있어야 합니다.
- **코드 영역의 지침**: `src/`, `apps/*/`, `packages/*/`, `examples/*/`에 코드가 생기면 그 영역의 `AGENTS.md`가 있어야 합니다.
- **분량**: 고정 규칙은 1,024바이트, `AGENTS.md` 하나는 1,536바이트, 고정 규칙과 한 경로의 상위 지침을 합쳐 4,096바이트를 넘을 수 없습니다.
- **중복과 자동 삽입**: 제목만 있는 지침, 상위 지침과 같은 줄, `@경로` 삽입은 허용하지 않습니다. `.omp/AGENTS.md`, 하위 폴더의 `.omp/`, `CLAUDE.md`처럼 지침을 가리거나 경쟁하는 파일도 허용하지 않습니다.
- **색인**: `ARCHITECTURE.md`와 `docs/`의 문서는 목차에 한 행씩만 있어야 합니다. 결정과 계획 기록은 각 폴더의 `README.md`에만 색인합니다.
- **링크**: 모든 Markdown은 README나 지침에서 링크를 따라 도달할 수 있어야 하고, 상대 링크는 프로젝트 안의 실제 파일을 가리켜야 합니다.

### 코드를 바꾸면 담당 문서도 고쳐야 합니다

`ci/check_doc_impact.py`는 첫 커밋 이후 Git 변경을 범위별로 나누고, 같은 변경에서 그 범위의 담당 문서가 실제로 달라졌는지 확인합니다.

| 바뀐 곳 | 함께 고쳐야 하는 문서 |
|---|---|
| `.omp/agents/` | `.omp/README.md` |
| `.omp/RULES.md`와 `.omp/` 설정 | `docs/engineering/OMP.md` |
| `ci/`, `.github/workflows/` | `ci/README.md` |
| `examples/<이름>/` | 그 예제의 `README.md` |
| `deploy/`, `infra/`, `ops/`, `Dockerfile*` | `docs/operations/RUNBOOK.md` |
| 테스트 코드 | `docs/engineering/TESTING.md` |
| 그 밖의 코드와 설정 | `docs/product/REQUIREMENTS.md` |
| 위 마지막 범위의 파일 추가·삭제, 주요 의존성 변경 | 추가로 `ARCHITECTURE.md` |
| `ARCHITECTURE.md` | 새로 승인한 ADR |

- 공백이나 HTML 주석만 바꾸거나 관련 없는 문서를 고쳐서는 통과하지 않습니다.
- 문서에 영향이 없는 변경은 커밋 메시지에 `Docs-Exempt: 범위=사유`를 남깁니다. 그 파일을 마지막으로 바꾼 커밋의 사유만 인정하므로, 이전 면제가 이후 수정까지 통과시키지 않습니다.
- Actions에서는 PR의 base 커밋이나 push 직전 커밋부터 비교합니다. 새 브랜치, 태그, 강제 푸시처럼 직전 커밋을 쓸 수 없으면 기본 브랜치와의 분기점부터 비교합니다.
- 경로 분류는 프로젝트 구조에 맞게 `check_doc_impact.py`에서 고칩니다.

자세한 기준은 [문서 영향 검사](template/ci/README.md#문서-영향-검사)에 있습니다.

### 아키텍처 결정은 ADR로 남기고 이력을 보호합니다

ADR(아키텍처 결정 기록)은 `docs/decisions/NNNN-이름.md`에 한 건씩 두고 상태를 `제안`, `승인`, `대체됨` 중 하나로 적습니다. [작성 양식과 절차](template/docs/decisions/README.md)는 생성물에 들어 있습니다.

- **형식**: 번호가 겹치지 않아야 하고 상태, 날짜, 결정자와 맥락·비교한 대안·결정·결과 항목이 채워져 있어야 합니다.
- **이력**: 승인한 결정은 내용을 고치거나 지우거나 이름을 바꿀 수 없습니다. 바꾸려면 새 ADR을 승인하고 두 문서를 서로 연결해 이전 것을 `대체됨`으로 둡니다.
- **구조 변경과의 연결**: `ARCHITECTURE.md`를 고치면 같은 변경에서 ADR을 새로 승인해야 합니다. 단순한 설명 정정이면 `adr` 면제 사유를 남깁니다.
- **승인 주체**: 검사는 형식과 이력만 봅니다. 승인은 의사 결정권자가 하며, 에이전트가 승인을 추정해 상태를 바꾸지 않도록 절차에 적었습니다.

### 서술과 동작이 맞는지 독립 리뷰어가 판정합니다

문서를 고쳤어도 내용이 새 동작과 어긋날 수 있습니다. `ci/review_docs.py`는 변경 diff, 담당 문서, 면제 사유를 모아 별도 리뷰어에게 판정을 맡깁니다.

- **격리**: 리뷰어는 빈 임시 폴더에서 도구 없이 실행되는 별도 OMP 프로세스입니다. 저장소, 네트워크, 대화, 다른 지침에 접근하지 못하고 넘겨받은 자료만 봅니다.
- **차단 조건**: 리뷰어가 모순이라고 판정하고, 인용한 문서 문장과 코드 줄이 실제 파일에 있는 것을 스크립트가 확인한 경우에만 실패합니다. 누락 의심, 판단 불가, 확인되지 않은 모순, 실행 실패는 모두 경고로 남깁니다.
- **기준의 보호**: 판정 기준과 모델 설정은 비교 기준 커밋의 것을 씁니다. 변경이 자신을 판정할 기준을 고칠 수 없습니다.
- **실행 시점**: 로컬에서는 주 작업자가 작업을 마칠 때 한 번, Actions에서는 PR마다 실행합니다. 저장소에 secret `OPENROUTER_API_KEY`가 없으면 건너뛰었다는 경고만 남기고 성공합니다.
- **한도**: 실행당 1달러, 10분입니다.

판정 기준과 격리 방식은 [문서 의미 리뷰](template/ci/README.md#문서-의미-리뷰)에 있습니다.

### 코드에는 설명 주석을 두지 않습니다

설명은 담당 문서에 적고 코드에는 근거가 되는 URL만 남깁니다. `ci/check_comments.py`가 언어에 관계없이 강제합니다.

- **허용되는 주석**: 줄마다 URL이 있는 주석, 첫 줄의 `#!`, `//go:embed`나 SPDX 라이선스 식별자처럼 등록된 컴파일러 지시뿐입니다. `# noqa` 같은 검사 억제 지시에도 같은 줄에 근거 URL이 있어야 합니다.
- **docstring**: Python의 docstring과 문자열만 있는 문장은 URL이 있어도 허용하지 않습니다.
- **대상**: Git 저장소에서는 추적 파일과 무시되지 않은 새 파일을 모두 봅니다. 파일 이름으로 주석 문법을 찾으며, Python·YAML·셸·HTML은 전용 판별기로, C 계열·JS/TS·Go·Rust·Kotlin·PHP·Ruby·SQL·CSS·XML·Terraform·Makefile·Dockerfile·INI·TOML 등은 문법 표로 읽습니다.
- **모르는 형식**: 표에 없는 형식의 텍스트 파일이 있으면 실패합니다. 주석 문법을 등록하거나 검사하지 않는 형식으로 등록해야 통과합니다. 문서, 데이터, lock 파일, `.env`는 검사하지 않는 형식으로 등록되어 있습니다.

기준과 등록 방법은 [주석 검사](template/ci/README.md#주석-검사)에 있습니다.

### 코드 파일의 크기를 제한합니다

에이전트는 파일을 통째로 읽습니다. 큰 파일은 작업과 무관한 내용까지 컨텍스트에 싣기 때문에 `ci/check_file_size.py`가 코드 파일 하나의 줄 수를 제한합니다.

- **상한**: 기본 500줄입니다. 주석 검사가 읽는 파일 전부에 적용하며 설정 파일과 테스트도 포함합니다. 문서, 데이터, lock 파일은 세지 않습니다.
- **예외**: 나눌 수 없는 파일은 [정책 파일](template/ci/README.md#정책-파일)에 그 파일만의 상한을 등록합니다. 등록한 파일이 기본 상한 안으로 줄거나 없어지면 등록을 지워야 통과합니다.

기준은 [파일 크기 검사](template/ci/README.md#파일-크기-검사)에 있습니다.

### 로컬과 GitHub Actions가 같은 검사를 실행합니다

`python3 ci/run.py` 하나가 로컬과 품질 워크플로의 공통 진입점입니다. 아래 순서로 실행하다가 처음 실패한 곳에서 멈춥니다.

| 순서 | 검사 | 확인하는 것 |
|---|---|---|
| 1 | `check_repository_hygiene.py` | `.gitignore`에 걸리는 파일을 추적하고 있지 않은지 확인합니다. `--target`과 `--workspace`를 주어 따로 실행하면 기준 브랜치 포함 여부와 미추적 파일도 실패로 처리합니다. |
| 2 | `check_omp.py` | 모델 역할과 역할 파일의 형식 |
| 3 | `check_documentation.py` | 문서 구조, 색인, 링크 |
| 4 | `check_comments.py` | 주석 원칙 |
| 5 | `check_file_size.py` | 코드 파일의 줄 수 상한 |
| 6 | `check_doc_impact.py` | 변경별 담당 문서 갱신과 ADR 이력 |
| 7 | `check_ci_layout.py` | CI 파일 배치와 워크플로의 필수 조건 |
| 8 | `ci/tests/` | 검사기 자체의 회귀 테스트 |
| 9 | 스타터 검사 | Python은 컴파일과 단위 테스트, Rust는 rustfmt, Clippy, 테스트 |

- `check_adr.py`와 `check_markdown_links.py`는 각각 문서 영향 검사와 문서 검사가 불러 씁니다.
- 검사기는 Python 3.11의 표준 라이브러리만 사용해 설치 단계가 없습니다. 문서 검사는 Git이나 OMP 인증 없이도 실행됩니다.
- `quality.yml`은 push와 PR마다, `doc-review.yml`은 PR마다 실행됩니다. 모델을 호출하는 의미 리뷰는 `ci/run.py`에 넣지 않고 따로 둡니다.
- 두 워크플로는 읽기 권한(`contents: read`)으로 실행하고, action을 커밋 SHA로 고정하며, checkout 자격 증명을 남기지 않습니다. `pull_request_target`을 쓰면 검사가 실패합니다.
- `ci/` 바로 아래에는 정해진 파일만 둘 수 있고, 검사기의 테스트는 `ci/tests/`에 둡니다. 검사나 워크플로를 바꾸면 `ci/README.md`도 같은 변경에서 고쳐야 합니다.

검사별 기준은 [CI 파이프라인](template/ci/README.md)에 있습니다.

### OMP 역할과 모델을 프로젝트에 고정합니다

`.omp/`는 프로젝트와 함께 버전 관리하는 OMP 설정입니다. 저장소 루트에서 `omp`를 실행하면 자동으로 읽습니다.

- **모델**: `config.yml`이 모델 역할 7개(`default`, `task`, `scout`, `reviewer`, `security-reviewer`, `sonic`, `smol`)의 모델을 정합니다. 기본값은 모두 OpenRouter의 deepseek 모델입니다.
- **역할**: 조사, 설계, 구현, 테스트, 검증, 리뷰, 문서화를 독립된 작업으로 나눌 때 쓰는 역할 9개가 들어 있습니다.
- **검사**: `ci/check_omp.py`가 모델 역할 누락, 설정에 섞인 자격 증명, 역할 파일의 형식을 확인합니다.
- **두지 않는 것**: 인증, 세션, 개인 설정은 프로젝트에 넣지 않습니다.

| 역할 | 책임 | 권한 |
|---|---|---|
| `researcher` | 현재 구현과 변경 영향 조사 | 읽기 |
| `architect` | 설계 대안과 경계 제안 | 읽기 |
| `implementer` | 승인된 범위 구현 | 편집, 실행 |
| `test-engineer` | 독립 기대값과 회귀 테스트 | 편집, 실행 |
| `verifier` | 완료 조건 재현과 증거 확인 | 읽기, 실행 |
| `code-reviewer` | 정확성·회귀·테스트 검토 | 읽기 |
| `architecture-reviewer` | 책임·인터페이스·의존 방향 검토 | 읽기 |
| `documentation` | 담당 문서와 탐색 경로 갱신 | 편집, 실행 |
| `doc-reviewer` | 코드와 담당 문서의 의미 정합성 판정 | 읽기. 문서 의미 리뷰에서는 도구 없이 실행 |

역할을 추가하거나 모델을 바꾸는 방법은 [OMP 프로젝트 설정](template/.omp/README.md)에 있습니다.

### 자동 검사가 보장하지 않는 것

- **문서의 사실성**: 구조 검사는 문서 내용이 맞는지 판정하지 못합니다. 의미 리뷰가 변경 범위 안의 모순을 찾지만 모델의 판정이라 실행마다 달라질 수 있고, 변경 범위 밖에서 이미 어긋난 문서는 찾지 않습니다.
- **의미상 중복**: 같은 지시를 다른 문장으로 쓴 중복은 잡지 못합니다.
- **주석 판별**: 문법 표는 근사입니다. 표에 없는 언어는 등록해야 하고, docstring 금지는 Python에서만 검사합니다.
- **ADR 승인**: 승인이 실제로 있었는지는 사람이 확인합니다.
- **fork에서 온 PR**: 저장소 설정에 따라 워크플로가 실행되지 않을 수 있고, 이 경로는 템플릿에서 실행해 확인하지 않았습니다. [설정 방법](template/ci/README.md#fork에서-온-pr)을 참고하세요.

이 항목들은 생성물의 [리뷰 기준](template/docs/engineering/REVIEW.md)에 따라 사람이 확인합니다.

## 템플릿 관리

| 경로 | 역할 |
|---|---|
| `create_project.py` | 생성기 |
| [template](template/) | 모든 프로젝트에 복사되는 공통 파일 |
| [examples](examples/) | `--starter`로 고르는 실행 예시 |
| `tests/` | 생성기 테스트 |
| `ci/run.py` | 생성기 테스트와 기본형, 전체 옵션 생성물의 검증 |

생성기는 `template/`과 `examples/`의 배포용 파일만 읽으므로 새 프로젝트는 독립적으로 옮겨 사용할 수 있습니다.

템플릿 제작에 사용한 `resell-hub/`는 로컬 전용 Git worktree입니다. GitHub에서 이 저장소를 클론하면 원본 없이도 프로젝트를 생성할 수 있습니다. 기준 커밋, 미커밋 작업에서 가져온 부분, 영역별 채택 근거는 [원본 검토 기록](SOURCE_REVIEW.md)에 있습니다.

템플릿 자체의 생성기와 모든 선택 조합을 확인하려면 저장소 루트에서 실행합니다. GitHub Actions도 같은 명령을 사용합니다.

```sh
python3 ci/run.py
```
