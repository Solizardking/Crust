<p align="center">
  <img src="../assets/readme-hero.svg" alt="Crust. 명세를 쓰고, 증거를 확인하세요. usdc_checkout 명세는 의무 3개 중 3개가 모델 수준에서 증명되었습니다." width="100%">
</p>

# 쉬운 말로 읽는 Crust 빠른 시작

이 페이지는 짧은 문장으로 쓰여 있습니다. 전체 내용은 [README](README.ko.md)에 있습니다.

**다른 언어:** [English](../../GETTING_STARTED.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [中文](README.zh-CN.md) · [日本語](GETTING_STARTED.ja.md)

> [!IMPORTANT]
> Crust 언어와 도구는 상업적 이용을 포함해 [Apache 2.0](../../LICENSING.md)에 따라 무료로 사용할 수 있습니다. Crust는 감사를 받지 않았으므로 아직 실제 자금을 맡기지 마세요.

## Crust가 하는 일

Crust는 서로 분리된 세 가지 일을 합니다:

1. 규칙을 증명합니다. 규칙은 `.crust` 파일에 작성하고, Lean 4가 검사합니다.
2. 작은 Solana 프로그램을 빌드하고 그 바이트를 검사합니다.
3. Rust와 TypeScript 클라이언트를 생성합니다.

규칙에 대한 증명은 프로그램에 대한 증명이 아닙니다. 프로그램을 검사하려면 4단계를 실행하세요.

<p align="center">
  <img src="../assets/readme-lanes.svg" alt="세 가지 분리된 워크플로: 모델 증명, 프로그램 빌드와 검사, 클라이언트 생성." width="100%">
</p>

## 용어

| 용어 | 의미 |
| --- | --- |
| 명세(spec) | `.crust` 파일입니다. 무엇이 참이어야 하는지를 기술합니다. |
| 의무(obligation) | 명세에 있는 문장 하나입니다. Lean이 검사합니다. |
| 영수증(receipt) | 무엇을 검사했는지 기록한 JSON 파일입니다. |
| ELF | 컴파일된 프로그램 파일입니다. 파일 이름은 `.so`로 끝납니다. |
| IDL | 명령어, 계정, 오류를 설명하는 JSON입니다. |
| 클라이언트(client) | 명령어를 준비하는 생성 코드입니다. 서명이나 전송은 하지 않습니다. |
| CU | 컴퓨트 유닛(Compute units)입니다. Solana 프로그램이 하는 작업량을 측정합니다. |

## 가장 빠른 시작

[5분 가이드](FIVE-MINUTES.ko.md)를 따라 해 보세요. 규칙을 작성하고, Solana 프로그램을 컴파일하고, 증명까지 해 봅니다. Lean은 필요 없습니다. 이 페이지의 단계는 명세와 기존의 고정된 프로그램을 위한 것입니다.

<a id="install"></a>

## 1. 설치

Python 3.10 이상을 사용하세요. 모든 명령은 저장소 루트에서 실행합니다. 지갑이나 RPC 엔드포인트는 필요 없습니다.

2단계와 3단계에는 Lean 4.36.0을 설치하세요. 버전은 [`lean-toolchain`](../../lean-toolchain)에 있습니다.

4단계와 6단계에는 다음 패키지를 설치하세요:

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
python3 -m pip install z3-solver==5.5.0
```

<a id="prove"></a>

## 2. 명세 증명하기

```bash
./crust prove chains/demos/usdc_checkout.crust --out /tmp/usdc.json
```

마지막 줄에는 `VERIFIED: 3/3 obligations proved (model-level)`가 나와야 합니다. "모델 수준(model-level)"은 증명의 대상이 명세라는 뜻입니다.

<a id="verify"></a>

## 3. 영수증 검증하기

```bash
./crust verify /tmp/usdc.json
```

이 명령은 Lean 검사를 다시 실행합니다. 종료 코드 0은 영수증이 올바르다는 뜻입니다.

<a id="artifact"></a>

## 4. 프로그램을 빌드하고 바이트 검사하기

```bash
./crust compile native/examples/counter.crust --target sbpf-counter --out /tmp/counter.so
./crust verify-artifact /tmp/counter.so --abi counter --spec counter.crust --out /tmp/counter.json
```

출력에 `symbolic: proved`와 `bytecode_verified: True`가 있어야 합니다. 이 결과는 이 파일에만 해당합니다. 컴퓨트 유닛이나 Crust가 모델링하지 않는 Solana의 부분은 다루지 않습니다.

Crust는 15가지 프로그램 형태를 빌드할 수 있습니다. 목록을 보려면 `./crust build --list-targets`를 실행하세요.

<a id="export"></a>

## 5. 클라이언트 생성하기

```bash
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402.idl.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
```

첫 번째 명령은 Anchor IDL을 기록합니다. 두 번째 명령은 Rust 클라이언트, `no_std` CPI 헬퍼, TypeScript 클라이언트를 기록합니다.

Crust는 Anchor IDL과 Rootbit 매니페스트도 읽습니다. [IDL 가져오기와 내보내기](../anchor-idl.md)와 [클라이언트 생성](../client-gen.md)을 참고하세요.

<a id="benchmark"></a>

## 6. 컴퓨트 유닛 측정하기

```bash
./crust bench draft-amm
```

이 명령은 로컬 테스트 VM에서 프로그램을 실행합니다. 수치는 나열된 입력에 대한 것일 뿐이며, 네트워크 수수료가 아닙니다.

다른 도구와의 비교 및 그 한계는 [README](README.ko.md#benchmarks)에 있습니다.

## 배포하기 전에

이 페이지의 명령은 로컬에서 실행됩니다. 트랜잭션에 서명하거나 전송하지 않습니다.

`crust solana deploy`는 다릅니다. 프로그램을 EdgeNet, Devnet, Mainnet에 올릴 수 있습니다. 이 프로그램들은 실험적이고 감사를 받지 않았습니다. 실제 돈으로 사용하지 마세요.

## 다음 단계

- [README](README.ko.md): 무엇이 증명되고 무엇이 증명되지 않는지
- [문서 색인](../INDEX.md)
- [다른 체인에서 오셨다면](../COMING-FROM.md)

---

*이 페이지는 번역본이며 영어 원문보다 오래되었을 수 있습니다. 내용이 다르면 [영어 원문](../../GETTING_STARTED.md)이 우선합니다. 영어 원문 커밋 `b257fe630890221306fb7375ec0b1e10f492bb30`을 기준으로 기계·AI 보조로 작성한 초안이며, 아직 원어민 검토가 기록되지 않았습니다.*
