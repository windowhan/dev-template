# Python CLI boilerplate

표준 라이브러리만 사용하는 작은 JSONL 처리 CLI 예제입니다. CLI, 애플리케이션 로직, 설정, I/O 어댑터를 분리해 실제 프로젝트의 명령과 외부 연동으로 교체하기 쉽게 구성했습니다.

## 포함된 패턴

- `argparse` 기반 서브커맨드와 명시적인 종료 코드
- `tomllib` 설정의 알 수 없는 필드 거부와 시작 시 검증
- `Protocol` 포트와 파일·표준 입출력 어댑터 분리
- 결과 전체가 준비된 뒤 임시 파일을 교체하는 원자적 파일 출력
- 크기 상한과 구조화된 오류 출력
- 인메모리 가짜 어댑터를 사용한 애플리케이션 테스트

## 실행

Python 3.11 이상이 필요합니다.

```bash
cd examples/python-cli
printf ' first\n\nsecond \n' | PYTHONPATH=src python -m boilerplate_cli run \
  --config config.example.toml \
  --input - \
  --output -
```

설정만 확인할 수도 있습니다.

```bash
PYTHONPATH=src python -m boilerplate_cli validate-config --config config.example.toml
```

패키지로 설치하면 `boilerplate-cli` 명령을 사용할 수 있습니다.

```bash
python -m pip install -e .
boilerplate-cli --help
```

## 테스트

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

새 프로젝트에 적용할 때에는 `PipelineConfig`와 `_transform()`을 도메인 규칙으로 교체하고, `LineSource`와 `RecordSink` 구현을 데이터베이스나 API 어댑터로 확장하면 됩니다. 애플리케이션 테스트는 외부 시스템 없이 포트 계약을 검증하는 예시로 유지할 수 있습니다.
