# CI 파이프라인

로컬과 GitHub Actions의 품질 워크플로(`quality.yml`)는 모두 `python3 ci/run.py`를 실행한다. 저장소 위생, OMP 설정, 문서 구조, 계획 항목, 코드 주석, 파일 크기, 변경 영향과 ADR 이력, CI 배치, 검사기 회귀 테스트와 선택한 스타터의 언어별 검사를 순서대로 수행한다. 모델을 호출하는 [문서 의미 리뷰](#문서-의미-리뷰)는 별도 명령과 워크플로로 실행한다.

| 검사 | 로컬 구현 | Actions |
|---|---|---|
| 프로젝트 품질 | `ci/run.py` | `.github/workflows/quality.yml` |
| 문서 의미 리뷰 | `ci/review_docs.py` | `.github/workflows/doc-review.yml` |

Git 최신성까지 확인하려면 먼저 원격을 가져온 뒤 별도로 실행한다.

```sh
git fetch origin
python3 ci/check_repository_hygiene.py --target origin/main --workspace
python3 ci/run.py
```

기본 브랜치 이름은 프로젝트에 맞게 바꾼다. 검사 구현이나 워크플로를 바꾸면 이 표와 `ci/tests/`의 실패 사례도 함께 갱신한다.

## 정책 파일

프로젝트마다 달라지는 값은 검사기 코드가 아니라 `ci/policy.toml`에 둔다. 검사기는 자기 표를 읽고, 표가 없거나 모르는 키가 있거나 값의 형식이 다르면 실패한다.

| 표 | 읽는 검사 | 내용 |
|---|---|---|
| `[files]` | [문서 검사](#문서-검사), [주석 검사](#주석-검사) | 파일을 직접 탐색할 때 건너뛸 디렉터리 이름 `walk_excludes` |
| `[file_size]` | [파일 크기 검사](#파일-크기-검사) | 코드 파일의 줄 수 상한 `max_lines`, 파일별 예외 상한 `caps` |
| `[documentation]` | [문서 검사](#문서-검사) | 지침의 바이트 한도, 필수 문서 `required`, `AGENTS.md`가 필요한 코드 경계 `guide_roots` |
| `[doc_impact]` | [문서 영향 검사](#문서-영향-검사), [문서 의미 리뷰](#문서-의미-리뷰) | 변경 범위와 담당 문서 `scopes`, 의존성 선언 파일의 이름 `manifests` |
| `[comments]` | [주석 검사](#주석-검사), [파일 크기 검사](#파일-크기-검사) | 파일 이름별 문법 `formats`, URL 없이 쓰는 지시 `directives`, 인터프리터별 문법 `shebangs`, 프로젝트가 정의한 문법 `syntaxes` |
| `[ci_layout]` | CI 배치 검사 | `ci/` 바로 아래에 둘 수 있는 파일 `files`, 필수 워크플로와 그 안에서 실행할 명령 `workflows` |
| `[review]` | [문서 의미 리뷰](#문서-의미-리뷰) | 실행당 비용과 시간, 범위당 자료 분량, 변경 파일 수의 한도 |

- 경로 패턴은 저장소 루트 기준이며 대소문자를 구분하지 않는다. `*`와 `?`는 `/`를 넘지 않는다. `**`는 경로 마디 하나를 통째로 차지할 때 여러 디렉터리에 걸쳐 일치한다. `{이름}`은 경로 마디 하나를 받아 같은 규칙의 `scope`와 `owner`에서 쓴다.
- 이 파일에도 [주석 검사](#주석-검사)가 적용되므로 값의 의미는 이 문서에 적는다.
- 이 파일을 바꾸면 [문서 영향 검사](#문서-영향-검사)의 `ci` 범위에 해당한다. 이 문서의 관련 설명을 함께 고치거나 면제 사유를 남긴다.
- `ci/tests/`는 검사 기제를 테스트 안에 적은 정책으로 검증하므로 정책 값을 바꿔도 그대로 통과한다. 예외는 둘이다. `test_policy.py`는 이 파일의 형식과 `scopes`의 담당 문서가 실제로 있는지 확인한다. 주석 검사와 파일 크기 검사의 테스트는 `[comments]`의 기본 등록을 쓴다.

## 저장소 위생 검사

`python3 ci/check_repository_hygiene.py`는 독립 Git 저장소에서만 동작하고, 그 밖에서는 건너뛴다.

- 저장소의 `.gitignore`에 걸리는 파일을 추적하고 있으면 실패한다. `git add -f`로 올린 `.env`, 캐시, 실행 산출물이 여기에 해당한다. `git rm --cached`로 추적을 해제하거나, 남겨야 하는 파일이면 `!경로` 규칙으로 무시 대상에서 뺀다.
- 저장소 밖의 ignore 설정(사용자 전역 설정, `.git/info/exclude`)은 보지 않는다. 그래서 로컬과 Actions의 판정이 같다.
- `--target`은 `HEAD`가 기준 커밋을 포함하는지, `--workspace`는 무시되지 않은 미추적 파일이 없는지 확인한다. `--strict-all-worktrees`는 다른 worktree도 기준을 포함하는지 확인한다. 이 셋은 `ci/run.py`에서 실행하지 않는다.

## fork에서 온 PR

fork에서 온 PR에는 두 워크플로의 `pull_request` 실행만 해당한다. 실행 여부와 secret 전달은 [GitHub의 fork 정책](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository#enabling-workflows-for-forks-of-private-repositories)이 정한다.

| 저장소 | 기본 동작 | 설정 위치 (Settings → Actions → General) |
|---|---|---|
| 비공개 | 두 워크플로를 실행하지 않는다. 문서 영향·ADR 검사도 돌지 않는다. | "Fork pull request workflows"의 "Run workflows from fork pull requests" |
| 공개 | secret 없이 실행한다. 처음 기여하는 사람의 실행은 쓰기 권한자의 승인을 기다린다. | "Approval for running fork pull request workflows from contributors" |

- 비공개 저장소에서 fork PR을 받으려면 "Run workflows from fork pull requests"만 켠다. 읽기 전용 토큰으로 secret 없이 실행되며 두 워크플로에는 그것으로 충분하다. 현재 값은 `gh api repos/<소유자>/<저장소>/actions/permissions/fork-pr-workflows-private-repos`로 확인한다. 조직이 정책을 꺼 두었으면 저장소에서 켤 수 없다.
- "Send secrets to workflows from pull requests"는 켜지 않는다. 모든 secret이 PR에 전달되어 fork가 고친 워크플로와 스크립트가 리뷰어 키를 읽을 수 있다.
- secret 없이 실행되면 품질 워크플로는 같은 기준으로 판정하고, 문서 의미 리뷰는 [건너뜀 경고](#actions-설정)만 남긴다. 서술과 동작의 일치는 [리뷰](../docs/engineering/REVIEW.md)에서 사람이 확인한다.
- 이 경로는 저장소 설정에 따라 달라 템플릿에서 실행해 확인하지 않았다. 처음 fork PR을 받을 때 두 워크플로가 실행됐는지 확인한다.

## 문서 검사

`python3 ci/check_documentation.py`는 Git이나 OMP 인증 없이 실행할 수 있다.

- 루트·`ci/`·`docs/`·`docs/plans/` 및 코드가 있는 `src/`, `apps/*/`, `packages/*/`, `examples/*/` 경계에 `AGENTS.md`를 둔다. 경로 특유의 제약과 검증 방법을 적고 상세 설명은 링크한다. 모든 하위 폴더에 만들 필요는 없다. 필수 문서는 [정책 파일](#정책-파일)의 `required`, 코드 경계는 `guide_roots`가 정한다.
- UTF-8 기준 `.omp/RULES.md`는 1,024바이트, 각 `AGENTS.md`는 1,536바이트, 고정 규칙과 한 경로의 상위 지침 합계는 4,096바이트 이하다. 한도는 정책 파일의 `rules_limit`, `guide_limit`, `chain_limit`이다. 제목뿐인 지침, 같은 경로에서 공백을 정리한 뒤 같은 지시문 줄, 본문 자동 삽입과 지침을 가리는 별도 설정은 허용하지 않는다.
- [문서 편집 기준](../docs/AGENTS.md)에 따라 원문마다 색인 행을 하나 둔다. 일반 문서는 진입점에서 링크로 찾을 수 있어야 한다. OMP가 경로로 찾는 지침과 역할 파일도 발신 링크는 검사한다.
- `docs/plans/`에서는 단계 폴더의 `README.md`만 목차에 색인한다. 항목 파일은 색인과 도달 여부를 보지 않고 발신 링크만 검사한다. 항목의 배치와 형식은 [계획 검사](#계획-검사)가 맡는다.

## 계획 검사

`python3 ci/check_plans.py`는 `docs/plans/`의 항목을 검사한다. 항목은 질문 하나 또는 작업 하나를 적은 파일이고, 항목의 상태는 그 파일이 놓인 폴더가 나타낸다. `--list`를 붙이면 폴더별 항목, 완료 조건의 진행, 다음에 쓸 번호를 출력한다. 목록은 검사가 실패해도 읽을 수 있는 항목으로 먼저 출력한다.

- `docs/plans/`에는 `AGENTS.md`, 단계 폴더 `future/`, `active/`, `completed/`의 `README.md`, 항목 파일만 둘 수 있다. 목록 문서, 다른 폴더, 다른 형식의 파일이 있으면 실패한다. 독립 Git 저장소에서는 추적 파일과 무시되지 않은 새 파일을, 그 밖에서는 [정책 파일](#정책-파일)의 `walk_excludes`에 없는 디렉터리의 모든 파일을 본다.
- 항목 파일은 단계 폴더 바로 아래의 `NNNN-short-title.md`이고 `# PLAN-NNNN 제목`으로 시작한다. 이름은 네 자리 번호 뒤에 영문 소문자로 시작하는 소문자·숫자·하이픈을 쓴다. 날짜로 시작하는 이름은 쓸 수 없다. 번호는 `0001`부터 쓰고 세 폴더를 통틀어 겹칠 수 없다. 제목은 하나만 쓰고 같은 이름의 절을 두 번 쓸 수 없다. `## 목표`는 비워 둘 수 없다.
- `- 상태:` 줄은 쓸 수 없다. `- 승인:` 줄과 `- 판정:` 줄은 제목 아래에 한 번씩만 쓴다. 코드 블록 안의 줄은 예시로 보고 읽지 않는다.
- 폴더마다 들어올 수 있는 조건은 그 폴더의 README에 있다: [future](../docs/plans/future/README.md), [active](../docs/plans/active/README.md), [completed](../docs/plans/completed/README.md). 다음 폴더의 조건을 적은 항목이 이전 폴더에 남아 있으면 실패하고, 조건을 채우지 않고 옮겨도 실패한다.
- Markdown 본문에 `PLAN-` 뒤 네 자리 숫자를 적으면 그 번호의 항목이 있어야 한다. 코드 블록 안은 보지 않는다.
- 비교 기준 커밋에 있던 번호가 사라지면 실패한다. 기준에서 `completed/`에 있던 항목이 다른 폴더에 있어도 실패한다. 비교 기준과 `--base`의 의미는 [문서 영향 검사](#문서-영향-검사)와 같다. `ci/run.py`가 같은 인수를 넘기므로 `--exempt`도 받지만 이 검사의 판정에는 쓰지 않는다. 독립 저장소가 아니거나 첫 커밋 전이면 이 두 가지만 생략한다.

검사는 적힌 내용과 폴더가 맞는지만 본다. 일이 끝났는데 조건을 체크하지 않은 경우, 승인 줄이 실제 승인인지, 한 항목에 여러 일을 묶었는지는 [리뷰](../docs/engineering/REVIEW.md)에서 확인한다.

## 주석 검사

`python3 ci/check_comments.py`는 코드에 설명을 남기지 않는다는 [고정 규칙](../.omp/RULES.md)을 언어에 관계없이 강제한다. 설명은 담당 문서에 두고 코드에는 근거가 되는 URL만 남긴다.

- 주석은 줄마다 `http://` 또는 `https://` URL이 있어야 한다. 같은 줄에 짧은 설명을 덧붙일 수 있고, 여러 줄 주석도 줄마다 검사한다. `///`, `/** */` 같은 문서 주석도 주석이다.
- Python의 docstring과 문자열만 있는 문장은 URL이 있어도 허용하지 않는다. `--help` 설명처럼 실행 중에 쓰는 문구는 상수에 담는다. 다른 언어에서 문자열로 쓰는 문서는 검사하지 않는다.
- 첫 줄의 `#!`는 주석으로 보지 않는다. 컴파일러, 빌드 도구, 런타임이 읽는 지시 가운데 글자를 덧붙이면 뜻이 달라지는 것은 [정책 파일](#정책-파일)의 `[comments.directives]`에 정규식으로 등록한 형태로만 URL 없이 쓸 수 있다. 기본 목록은 Go의 `//go:`, `//line`, `//export`와 `//` 줄로 쓴 `#cgo`·`#include`, SPDX 라이선스 식별자, Dockerfile의 `# syntax=` 같은 파서 지시, Vyper의 `# pragma`와 `# @version`, Ruby의 `# frozen_string_literal:` 같은 매직 주석, TypeScript의 `/// <reference />`다.
- `# noqa`, `# type: ignore`처럼 뒤에 글자를 붙일 수 있는 검사 억제 지시는 등록하지 않고 같은 줄에 근거 URL을 단다.
- 독립 Git 저장소에서는 추적 파일과 무시되지 않은 새 파일을 검사한다. 그 밖에는 정책 파일의 `walk_excludes`에 없는 디렉터리의 모든 파일을 검사한다.
- 주석 문법은 정책 파일의 `[[comments.formats]]`에서 파일 이름에 맞는 첫 행으로 정한다. `names`는 공백으로 나눈 이름 패턴이고 대소문자를 구분하지 않는다. `syntax`는 문법 이름이고, `skip`은 검사하지 않는 형식이다. 기본 문법 이름은 `check_comments.py`의 `SYNTAXES`에 있다.
- Python, YAML, 셸, HTML은 전용 판별기로 읽고, 나머지는 주석과 문자열의 정규식을 나열한 문법으로 읽는다. HTML에서는 `<!-- -->`와 `<script>`, `<style>` 안의 주석을 찾는다. 확장자 없는 스크립트는 `#!` 줄의 인터프리터를 `[comments.shebangs]`에서 찾는다. Markdown 같은 문서, 데이터, lock 파일과 비밀값을 담는 `.env`는 `skip`으로 등록되어 있다.
- 표에 없는 형식의 텍스트 파일이 있으면 실패한다. 맞는 문법 행의 `names`에 이름 패턴을 추가하거나 `skip` 행에 추가하고, 문자열 안의 주석 기호를 포함한 사례를 `ci/tests/test_comments.py`에 넣는다. 확장자가 여러 언어에 쓰이면 프로젝트의 언어에 맞게 고친다. 내용이 없거나 NUL 바이트가 있는 파일은 건너뛴다.
- 정규식 문법은 근사다. 문법에 없는 문자열이나 블록 주석 형태(예: Ruby의 `%{}`), 한 파일에 섞인 다른 언어에서는 판별이 어긋날 수 있다. YAML에서는 `run:` 키의 블록 스칼라만 셸 스크립트로 읽는다. 이런 부분은 [리뷰](../docs/engineering/REVIEW.md)에서 확인한다.

기본 문법에 없는 언어는 정책 파일에 문법을 정의하고 `formats`에 연결한다. `comments`는 주석 하나 전체와 일치하는 정규식, `strings`는 주석 기호를 품을 수 있는 문자열의 정규식, `nested`는 중첩되는 블록 주석을 여는 기호와 닫는 기호다. 기본 문법과 같은 이름이나 빈 문자열과 일치하는 정규식은 쓸 수 없다.

```toml
[comments.syntaxes.lua]
comments = ['--\[\[[\s\S]*?(?:\]\]|\Z)', '--[^\n]*']
strings = ['"(?:\\.|[^"\\\n])*"']

[[comments.formats]]
syntax = "lua"
names = "*.lua"
```

## 파일 크기 검사

`python3 ci/check_file_size.py`는 코드 파일 하나의 줄 수가 [정책 파일](#정책-파일)의 `max_lines`(기본 500)를 넘으면 실패한다. 작업자는 파일을 통째로 읽으므로, 큰 파일은 작업과 무관한 내용까지 컨텍스트에 싣는다.

- 대상은 [주석 검사](#주석-검사)가 읽는 파일 전부다. 설정 파일과 테스트도 포함한다. 문서, 데이터, lock 파일처럼 검사하지 않는 형식으로 등록된 파일은 세지 않는다.
- 상한을 넘으면 책임별로 파일을 나눈다.
- 나눌 수 없는 파일은 `caps`에 `"경로" = 줄 수`로 그 파일만의 상한을 등록한다. 등록한 파일도 자기 상한을 넘으면 실패한다.
- 등록한 파일이 `max_lines` 이내로 줄었거나 없어졌으면 등록을 지워야 통과한다.

## 문서 영향 검사

`python3 ci/check_doc_impact.py`는 첫 커밋 이후 `HEAD`와 작업 트리를 비교한다. 스테이징 여부와 무관하게 추적 파일, 삭제, ignore되지 않은 새 파일을 포함한다. 이동은 삭제와 추가 양쪽을 검사한다. 커밋한 변경까지 보려면 `python3 ci/run.py --base origin/main`처럼 비교 기준을 지정한다. 독립 저장소가 아니거나 첫 커밋 전이면 diff만 생략하고 ADR 형식과 관계는 검사한다.

| 변경 범위 (위에서부터 적용) | 갱신할 원문 | 면제 키 |
|---|---|---|
| `.omp/agents/` | `.omp/README.md` | `roles` |
| `.omp/RULES.md`와 `.omp/` 설정 | `docs/engineering/OMP.md` | `omp` |
| `ci/`, `.github/workflows/` | `ci/README.md` | `ci` |
| `examples/<이름>/` | 해당 예제의 `README.md` | `examples/<이름>` |
| `deploy/`, `infra/`, `ops/`, `Dockerfile*` | `docs/operations/RUNBOOK.md` | `operations` |
| `tests/` 아래 또는 `test_*` | `docs/engineering/TESTING.md` | `testing` |
| 나머지 코드와 설정 | `docs/product/REQUIREMENTS.md` | `product` |
| 위 마지막 범위에서 파일 추가·삭제 또는 주요 의존성 선언 변경 | 추가로 `ARCHITECTURE.md` | `architecture` |
| `ARCHITECTURE.md` 내용 변경 | [ADR](../docs/decisions/README.md) 신규 승인 또는 기존 제안 승인 | `adr` |

역할·고정 규칙을 제외한 Markdown 자체는 다른 문서 갱신을 유발하지 않는다. 단, 아키텍처와 ADR에는 위 결정 규칙이 적용된다. 같은 비교 범위에서 담당 원문이 실제로 달라져야 한다. 공백이나 HTML 주석만 바꾸거나 관련 없는 문서만 고쳐서는 통과하지 않는다.

범위는 [정책 파일](#정책-파일)의 `[doc_impact]`가 정한다. `ARCHITECTURE.md`를 고치면 ADR을 요구하는 마지막 행만 검사기에 고정되어 있다. 프로젝트 구조가 다르면 `scopes`와 위 표를 함께 고친다.

- 규칙은 위에서부터 보고, 경로가 `paths` 중 하나와 맞는 첫 규칙만 적용한다.
- `scope`는 면제 키, `owner`는 갱신할 원문이다. 둘 다 없는 규칙에 걸린 파일과 어느 규칙에도 맞지 않는 파일은 문서 갱신을 요구하지 않는다.
- `structural = true`인 규칙은 파일을 추가·삭제하거나 `manifests`에 있는 이름의 파일을 바꾸면 `ARCHITECTURE.md`도 요구한다.

### 문서에 영향이 없을 때

커밋 전에는 `python3 ci/run.py --exempt 'product=변수명만 변경해 입력과 출력은 동일함'`으로 예행 검사한다. 다른 범위도 면제해야 한다면 `--exempt`를 반복한다. 이 인수는 미커밋 변경에만 적용되고 저장되지 않는다.

커밋 메시지에 줄 머리에서 시작하는 `Docs-Exempt: 범위=사유`를 범위마다 한 줄씩 남긴다. 메시지의 어느 줄에 있어도 되고 Git trailer 블록일 필요는 없다.

```text
Docs-Exempt: product=파서 분리 전후의 출력과 오류 계약이 동일함
Docs-Exempt: architecture=기존 모듈 안의 파일 분리로 공개 경계는 유지됨
```

각 파일을 마지막으로 바꾼 커밋(병합 커밋 제외)의 메시지만 인정한다. 그 파일을 다시 수정하면 사유도 다시 남긴다. GitHub squash 병합의 기본 메시지는 PR 커밋 메시지를 이어 붙여 사유 줄을 보존한다. 메시지를 직접 고치거나 저장소가 PR 제목·설명만 쓰도록 설정되어 있으면 사유 줄을 옮겨 적는다. 이전 커밋의 면제, 빈 사유, 다른 범위의 면제는 대신 쓸 수 없다. 사유의 타당성과 설명의 정확성은 [문서 의미 리뷰](#문서-의미-리뷰)가 먼저 판정하고 [리뷰](../docs/engineering/REVIEW.md)에서 확정한다.

Actions는 PR의 base SHA 또는 push 직전 SHA부터 검사한다. 새 브랜치·태그처럼 직전 SHA가 없거나(GitHub는 0으로 채운 값을 보낸다) 강제 푸시로 직전 커밋이 사라졌으면 기본 브랜치와의 분기점부터 검사한다. 이미 기본 브랜치에 있는 커밋을 가리키는 태그와 브랜치에는 비교할 변경이 없다. 기본 브랜치 자체의 최초 푸시와 강제 푸시는 첫 커밋 이후 전체를 검사한다. CI에서는 로컬 면제 인수를 받지 않는다.

## 문서 의미 리뷰

`python3 ci/review_docs.py`는 [문서 영향 검사](#문서-영향-검사)와 같은 범위 분류로 변경 diff, 담당 문서의 현재 내용, 면제 사유를 모아 독립 리뷰어에게 서술과 동작이 맞는지 묻는다. `--base`와 `--exempt`의 의미도 같다. 로컬에서는 작업을 마칠 때 한 번, Actions에서는 PR마다 실행한다.

| 판정 | 의미 | 처리 |
|---|---|---|
| `contradiction` | 담당 문서나 면제 사유가 변경 후 동작과 양립하지 않는다 | 인용이 검증되면 차단, 아니면 경고 |
| `missing` | 바뀐 동작이 담당 문서에 없다 | 경고 |
| `unverifiable` | 받은 자료로 판정할 수 없다 | 경고 |
| `consistent` | 지적할 내용이 없다 | 통과 |

종료 코드는 검증된 모순이 있을 때만 1이다. 스크립트는 리뷰어의 인용을 다음 기준으로 직접 확인한다.

- 문서 인용이 그 범위 담당 문서의 현재 내용이나 그 변경에 적용된 면제 사유에 있다. `adr` 범위의 담당 문서는 이번에 바뀐 ADR이다.
- 코드 인용이 그 범위에서 변경된 파일의 현재 또는 변경 전 내용에 있다.
- 인용이 원문 전체이거나, 공백을 정리한 뒤 8자 이상이다.

그 밖의 모든 경우는 통과로 표시하지 않고 종료 코드 0과 경고로 남긴다. 확인되지 않은 모순, 리뷰어가 판정하지 않은 범위, 실행 실패(인증, 비용·시간 한도, 형식 위반), `omp`가 없는 환경, 비교 기준이나 리뷰 기준을 읽지 못한 경우가 여기에 해당한다. 경고와 차단에 대한 이의는 [리뷰](../docs/engineering/REVIEW.md)에서 사람이 판단한다.

### 리뷰어 격리

리뷰어는 빈 임시 디렉터리에서 도구 없이 실행하는 별도 `omp -p` 프로세스다. 저장소 파일, 네트워크, 대화, `AGENTS.md`, 고정 규칙, skill, 메모리에 접근하지 못하고 스크립트가 넘긴 자료만 본다.

- 판정 기준([리뷰어 역할](../.omp/agents/doc-reviewer.md))과 모델 설정(`.omp/config.yml`의 `reviewer` 역할)은 비교 기준 커밋의 내용을 쓴다. 변경이 자신을 판정할 기준을 고칠 수 없고, 기준 커밋에 역할 파일이 없으면 리뷰하지 않고 경고한다.
- 변경 내용은 실행마다 달라지는 구분 토큰 안에 자료로만 넣어 시스템 프롬프트 파일로 전달한다. OMP가 입력 프롬프트의 `@경로`를 파일 내용으로 바꾸기 때문에 입력에는 고정된 요청 문장만 보낸다.
- 실행당 1달러·10분, 범위당 자료 10만 자, 변경 파일 400개의 한도는 [정책 파일](#정책-파일)의 `[review]`에 있다. 한도를 넘은 문서와 파일은 생략 목록으로만 전달되어 판단 불가 경고가 될 수 있다. `omp`가 시간 한도를 넘기고도 끝나지 않으면 5분 뒤에 중단하고 경고한다.
- 담당 문서와 새 파일의 내용은 저장소 안의 일반 파일일 때만 읽고, 심볼릭 링크를 거치는 경로는 자료에 넣지 않는다. 변경 diff는 `.gitattributes`와 외부 diff·textconv 설정을 무시하고 텍스트로 읽으므로 변경이 자신의 diff를 숨길 수 없다.
- 경고와 차단 문구는 출력 가능한 문자만 한 줄로 내보낸다. 판정이나 경로에 섞인 제어 문자가 터미널이나 워크플로 명령으로 해석되지 않는다.

### Actions 설정

`.github/workflows/doc-review.yml`은 저장소 secret `OPENROUTER_API_KEY`가 있을 때만 고정된 버전의 OMP를 설치하고, 키는 리뷰 단계에만 전달한다. secret이 없거나 설치에 실패하면 작업을 실패시키지 않고 건너뜀 경고를 남긴다. [fork에서 온 PR](#fork에서-온-pr)에는 secret이 전달되지 않아 같은 경로를 탄다. provider를 바꾸면 `.omp/config.yml`의 모델과 워크플로의 secret 이름을 함께 바꾼다. 병합을 막으려면 저장소 설정에서 이 작업을 필수 상태 검사로 지정한다. 배치 검사는 주석을 뺀 워크플로 본문에서 필수 문자열만 확인하므로 워크플로 변경 자체는 사람이 리뷰한다.

### 한계

판정은 모델에 의존해 같은 변경도 실행마다 달라질 수 있고, 변경에 섞인 문장이 판정을 왜곡할 수 있다. 리뷰어는 받은 자료 밖을 읽거나 실행할 수 없으므로 그 피해는 잘못된 통과·경고·차단에 그친다. 같은 이유로 diff에 없는 호출자나 주변 코드는 판단에 쓰지 못한다. 차단이 오탐이면 문서를 더 정확히 고쳐 다시 실행하고, 그래도 남으면 관리자가 근거를 확인해 병합을 결정한다. 변경 범위 밖에서 이미 어긋난 문서는 찾지 않는다.
