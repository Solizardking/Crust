<!-- DOCS-ZH-TW-01 | GETTING_STARTED.md @ 4dafafcf869407c54e0274a2d7f92eb6e0464862 | AI translation (OpenAI Codex) | native-reviewed by NextBai (2026-12-28) -->

<p align="center">
  <img src="../../docs/assets/readme-hero.svg" alt="Crust。撰寫規格，檢查佐證。usdc_checkout 規格的 3 項證明義務均已在模型層級證明（3/3）。" width="100%">
</p>

# Crust 快速入門（繁體中文）

這裡用短句說明每個步驟。想看完整介紹，請讀 [README.md](README.zh-TW.md)。

其他語言：[English](../../GETTING_STARTED.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [中文](README.zh-CN.md) · [日本語](GETTING_STARTED.ja.md) · [한국어](README.ko.md)

> [!IMPORTANT]
> Crust 語言和工具採用 [Apache 2.0](../../LICENSING.md) 授權，可免費使用，也可商用。Crust 尚未經過稽核，請勿用來處理真實資金。

## Crust 能做什麼

以下三件事可以分開做。

1. 驗證規則。把規則寫進 `.crust` 檔案裡，再由 Lean 4 檢查。
2. 建置小型 Solana 程式，並檢查其位元組。
3. 產生 Rust 和 TypeScript 用戶端。

即使規則成立，仍要另外檢查程式是否符合規則。做法見步驟 4。

<p align="center">
  <img src="../../docs/assets/readme-lanes.svg" alt="三項獨立流程：證明模型、建置並檢查程式、產生用戶端。" width="100%">
</p>

## 術語表

| 術語 | 說明 |
| --- | --- |
| spec（規格） | 用來寫明哪些條件必須成立的 `.crust` 檔案。 |
| obligation（證明義務） | 規格中須由 Lean 檢查的一個命題。 |
| receipt（驗證紀錄） | 記錄檢查項目的 JSON 檔案。 |
| ELF | 編譯後的程式檔，副檔名為 `.so`。 |
| IDL | 以 JSON 格式描述指令、帳戶和錯誤。 |
| client（用戶端） | 自動產生的程式碼，負責準備指令，不會簽署或送出指令。 |
| CU（運算單位） | 用來衡量 Solana 程式執行的工作量。 |

## 快速上手

想先跑一次完整流程，請跟著[五分鐘指南](../../docs/FIVE-MINUTES.md)操作。從寫規則、編譯 Solana 程式到證明程式符合規則，全程都用不到 Lean。若要驗證規格，或使用早期採固定架構的程式，請接著看下面的步驟。

<a id="install"></a>

## 1. 安裝

請使用 Python 3.10 以上版本。所有指令都要在儲存庫根目錄執行。無須錢包或 RPC 端點。

步驟 2 和 3 會用到 Lean 4.36.0。版本資訊見 [`lean-toolchain`](../../lean-toolchain)。

請先安裝下列套件，步驟 4 和 6 會用到。

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
python3 -m pip install z3-solver==5.5.0
```

<a id="prove"></a>

## 2. 證明規格成立

```bash
./crust prove chains/demos/usdc_checkout.crust --out /tmp/usdc.json
```

最後一行必須顯示 `VERIFIED: 3/3 obligations proved (model-level)`。其中的「model-level」表示只證明了模型層級的規格。

<a id="verify"></a>

## 3. 驗證紀錄

```bash
./crust verify /tmp/usdc.json
```

這個指令會讓 Lean 再檢查一次。若結束代碼為 0，表示驗證紀錄正確。

<a id="artifact"></a>

## 4. 建置程式並檢查位元組

```bash
./crust compile native/examples/counter.crust --target sbpf-counter --out /tmp/counter.so
./crust verify-artifact /tmp/counter.so --abi counter --spec counter.crust --out /tmp/counter.json
```

輸出必須包含 `symbolic: proved` 和 `bytecode_verified: True`。這份結果只適用於剛才建置的檔案。檢查範圍不包括運算單位，也不包括 Crust 尚未納入模型的 Solana 功能。

Crust 支援 14 種程式架構。執行 `./crust build --list-targets` 即可查看清單。

<a id="export"></a>

## 5. 產生用戶端

```bash
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402.idl.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
```

第一個指令會把 Anchor IDL 寫入檔案，第二個指令則會產生 Rust 用戶端、`no_std` CPI 輔助工具及 TypeScript 用戶端。

Crust 也能讀取 Anchor IDL 和 Rootbit 資訊清單。詳見 [IDL 匯入與匯出](../../docs/anchor-idl.md)和[產生用戶端](../../docs/client-gen.md)。

<a id="benchmark"></a>

## 6. 量測運算單位

```bash
./crust bench draft-amm
```

這個指令會在本機的測試用虛擬機器裡執行程式。輸出的數字只代表列出的輸入消耗了多少運算單位，無法用來推算網路手續費。

想比較其他工具的表現，請先看 [README 的效能評測](README.zh-TW.md#benchmarks)。

## 部署前須知

前面各步驟用到的指令都在本機執行，不會簽署或送出交易。

`crust solana deploy` 則可將程式部署至 EdgeNet、Devnet 或 Mainnet。這些程式仍在實驗階段，尚未經過稽核，請勿投入真實資金。

## 下一步

- [README](README.zh-TW.md) 說明證明涵蓋與未涵蓋的範圍
- [文件索引](../../docs/INDEX.md)
- [從其他區塊鏈轉入](../../docs/COMING-FROM.md)
