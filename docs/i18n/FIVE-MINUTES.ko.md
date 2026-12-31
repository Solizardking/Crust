# 5분 만에 해 보는 첫 검사된 프로그램

Solana 프로그램을 컴파일하고, 규칙을 증명하고, 규칙 하나를 일부러 깨뜨려 본 다음, 누구나 확인할 수 있는 영수증을 남기게 됩니다. 지갑도, RPC 엔드포인트도, SOL도, Lean도 필요 없습니다.

이 프로그램은 AI 에이전트의 지출 한도입니다. 소유자가 한도를 정하면, 어떤 호출 순서로도 지출이 한도를 넘을 수 없습니다.

이 가이드는 웹 페이지로도 있으며, 이어지는 단계들도 함께 실려 있습니다: [crust.trade/start](https://crust.trade/start).

**다른 언어:** [English](../FIVE-MINUTES.md) · [日本語](FIVE-MINUTES.ja.md)

## 브라우저에서

1. [Studio에서 스타터를 엽니다](https://studio.crust.trade/#program=agent_budget). 편집기에 `agent_budget.crust`가 들어 있습니다.
2. **Build and prove**를 선택하거나 Ctrl+Enter(Mac에서는 ⌘+Enter)를 누르세요. Studio가 프로그램을 컴파일하고 가능한 모든 입력에 대해 모든 규칙을 검사합니다. *9 of 9 proved*가 표시되어야 합니다.
3. **Break a rule**을 선택하세요. 한도를 검사하는 줄이 빠진 사본이 열립니다. Studio는 더 이상 성립하지 않는 규칙과, 그 규칙을 깨뜨리는 입력을 보여 줍니다. **Go to line**을 누르면 해당 규칙으로 이동합니다.
4. `agent_budget.crust` 탭으로 돌아가 다시 빌드한 다음 **Download receipt**를 선택하세요. `agent_budget.proof.json`을 받게 됩니다. 소스도 함께 저장하려면 **Download .crust**를 사용하세요.

직접 시작하려면 **New**를 선택하세요. **Copy link**는 링크를 받은 사람 누구나 Studio에서 내 파일을 열 수 있는 링크를 만들어 줍니다. 코드가 링크 안에 들어 있으므로, 비공개로 두고 싶은 코드의 링크는 공유하지 마세요.

내 컴퓨터에서 Studio를 실행하려면 `crust studio`를 사용하고, 파일을 바로 열려면 `crust studio my_program.crust`를 실행하세요.

Studio는 CPU 시간 20초가 지나면 증명을 중단합니다. 런치패드 예제처럼 큰 프로그램은 명령줄을 사용해야 합니다.

## 내 컴퓨터에서

Linux 또는 macOS, Python 3.10 이상이 필요합니다:

```bash
curl -fsSL https://crust.trade/install.sh | sh
```

새 터미널을 연 다음 실행하세요:

```bash
crust new solana-program --out my_program.crust
crust program my_program.crust --out-dir build
```

마지막 줄들은 다음과 같아야 합니다:

```
agent_budget: PROVED. 9 of 9 rules, 1744 bytes, 0.8 s
Wrote agent_budget.idl.json, agent_budget.proof.json, agent_budget.so to build
```

이제 `require amount <= budget.limit - budget.spent;` 줄을 삭제하고 두 번째 명령을 다시 실행하세요. Crust는 한도를 초과해 지출하는 입력과 함께 `BROKEN`을 출력하고, 프로그램은 기록하지 않습니다.

## GitHub에서 증명하기

GitHub은 푸시할 때마다 지갑, 키, RPC 없이 프로그램을 다시 증명할 수 있습니다. `agent_budget.crust`를 저장소 최상위에 두고, 다음 파일을 `.github/workflows/crust.yml`로 추가하세요. [시작 페이지](https://crust.trade/start#github)에서는 두 파일이 이미 내용까지 채워진 상태로 GitHub에서 열립니다.

```yaml
name: Crust
on: [push, pull_request]
permissions:
  contents: read
jobs:
  prove:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          persist-credentials: false
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          repository: Solizardking/Crust
          ref: cfdfa3b928a639d0c1dc462dd656dcd9d3a228b0
          path: .crust
          persist-credentials: false
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5.6.0
        with:
          python-version: '3.12'
      - run: pip install z3-solver==5.5.0
      - name: Compile and prove every program
        run: for f in *.crust; do python .crust/crust program "$f" --out-dir target/deploy; done
      - uses: Solizardking/Crust@cfdfa3b928a639d0c1dc462dd656dcd9d3a228b0
        with:
          mode: receipt
      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2
        with:
          name: crust
          path: |
            target/deploy
            ${{ runner.temp }}/crust-build-receipt.json
```

깨뜨릴 수 있는 규칙이 하나라도 있으면 실행이 실패합니다. 모든 규칙이 성립하면 실행 페이지에 각 프로그램의 크기와 해시가 표시되고, `crust` 다운로드에는 프로그램, 증명 영수증, [빌드 영수증](../build-receipt.md)이 들어 있습니다. 저장소 최상위의 모든 `.crust` 파일이 대상이므로, 워크플로를 바꾸지 않고도 자신의 프로그램을 추가할 수 있습니다. Crust는 하나의 커밋에 고정되어 있습니다.

## 영수증 확인하기

소스가 있으면 Studio에서 내려받은 영수증까지 누구나 확인할 수 있습니다:

```bash
crust program agent_budget.crust --receipt agent_budget.proof.json
```

`MATCHES`는 Crust가 이 컴퓨터에서 프로그램을 다시 컴파일하고 증명해 같은 바이트와 같은 판정을 얻었다는 뜻입니다. 영수증에 적힌 내용은 어느 것도 신뢰하지 않습니다. 영수증에는 이를 만든 Crust 버전, 컴파일러 해시, Z3 버전도 기록됩니다.

## 앱에서 사용하기

[SDK 가이드](../../sdk/README.md)에는 결제, 토큰 회계, 에이전트 정책을 다루는 Python 및 TypeScript 예제가 있습니다. Python 예제는 로컬 Solana VM에서 프로그램을 실행합니다:

```bash
crust python ~/.crust/src/sdk/python/examples/agent_policy.py
```

## 지금 가진 것과 아직 없는 것

증명이 다루는 범위는 컴파일된 바이트와 파일에 작성된 규칙입니다. 작성하지 않은 규칙은 검사되지 않습니다. 이것은 보안 감사가 아니며 Crust 자체도 감사를 받지 않았으므로 아직 실제 자금에는 사용하지 마세요. [증명 범위](../write-a-program.md#what-is-proved)를 참고하세요.

## 막히는 부분이 있다면

잘 되든 안 되든 [첫 프로그램 보고](https://github.com/Solizardking/Crust/issues/new?template=first-program.yml)로 알려 주세요. 어디에서 막혔는지, 얼마나 걸렸는지 알고 싶습니다.

다음: [직접 프로그램 작성하기](../write-a-program.md).

---

*이 페이지는 번역본이며 영어 원문보다 오래되었을 수 있습니다. 내용이 다르면 [영어 원문](../FIVE-MINUTES.md)이 우선합니다. 영어 원문 커밋 `b257fe630890221306fb7375ec0b1e10f492bb30`을 기준으로 기계·AI 보조로 작성한 초안이며, 아직 원어민 검토가 기록되지 않았습니다.*
