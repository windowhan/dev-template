# Rust CLI 스타터

외부 크레이트 없이 시작하는 작은 Rust 바이너리 예시다. 텍스트 파일 또는 표준 입력을 받아 줄, 단어, 바이트 수를 출력한다.

## 구조

- `src/main.rs`는 운영체제 입력과 종료 코드만 연결한다.
- `src/lib.rs`는 인자 해석과 핵심 동작을 소유한다. 공개 진입점 `run`은 입력과 출력을 주입받고, 인자로 UTF-8이 아닌 파일 경로도 받는다.
- `tests/cli.rs`는 바이너리가 사용하는 공개 진입점 전체를 검증한다.

이 경계를 유지하면 핵심 동작을 테스트하기 위해 프로세스를 띄울 필요가 없고, 이후 다른 바이너리를 추가해도 같은 라이브러리를 재사용할 수 있다.

## 실행

```sh
cargo run -- summarize README.md
printf 'one two\nthree\n' | cargo run -- summarize -
```

도움말은 인자 없이 실행하거나 `cargo run -- help`로 확인한다. 실패는 표준 오류에 기록되고 프로세스는 실패 코드로 종료한다.

## 검증

```sh
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
```

프로젝트 이름과 명령을 바꿀 때에는 `Cargo.toml`의 패키지 이름, `src/main.rs`의 라이브러리 경로, `src/lib.rs`의 사용법 문구를 함께 바꾼다.
