<!-- DOCS-ZH-TW-01 | README.md @ 4dafafcf869407c54e0274a2d7f92eb6e0464862 | AI translation (OpenAI Codex) | native-reviewed by NextBai (2026-12-28) -->

<h1 align="center">Crust</h1>

<p align="center"><strong>用 Crust 寫 Solana 程式，驗證程式是否遵守你訂下的規則。</strong></p>

<p align="center">
  <a href="https://bounty.crust.trade/contribute"><img src="https://bounty.crust.trade/api/board.svg" alt="Crust 即時賞金看板，列出開放中、進行中、已驗收及已付款的名額與參與者的 GitHub 帳號。BOUNTIES.md 也提供同一份資料。" width="100%"></a>
</p>
<p align="center"><a href="https://bounty.crust.trade">開啟即時看板</a> · <a href="../../BOUNTIES.md">儲存庫快照</a> · <a href="https://crust.trade/bounty.md">AI 代理快速入門</a></p>

<p align="center">
  <a href="https://studio.crust.trade/#program=agent_budget"><strong>在瀏覽器試用</strong></a>
  · <a href="#quickstart"><strong>快速入門</strong></a>
  · <a href="../../docs/INDEX.md">文件</a>
  · <a href="#benchmarks">效能評測</a>
  · <a href="https://bounty.crust.trade/contribute"><strong>參與貢獻</strong></a>
  · <a href="https://crust.trade">官方網站</a>
  · <a href="https://x.ai/bot/ndRfSS3Jj4l3F8qHm-5KO"><strong>在 Grok 上使用 Crust Bot</strong></a>
  · <a href="https://discord.gg/GHHR4vXNk">Discord</a>
  · <a href="https://x.com/crustlanguage">X</a>
</p>

<p align="center">
  <a href="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg" alt="預覽版檢查"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg" alt="x402 結算"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg" alt="CTC1 開發人員預覽版"></a>
</p>

把程式和規則寫在同一個 `.crust` 檔案中。Crust 會將程式編譯成 sBPF v3，再用 Z3 求解器直接針對編譯後的位元組，證明程式符合規則。每次驗證都會留下紀錄，寫明檢查了哪些項目、哪些沒檢查。

> [!IMPORTANT]
> Crust 目前仍是開發者預覽版。語言和工具採用 [Apache 2.0](../../LICENSING.md) 開放原始碼授權，可供商用。授權範圍不含 Crust 名稱、網站及代管的 Studio 服務。Crust 尚未經過獨立稽核，請勿用來處理真實資金。

## 看看 Crust 如何運作

這個範例限制了 AI 代理能花多少錢。[在 Studio 開啟範例](https://studio.crust.trade/#program=agent_budget)，先證明規則成立，再試著找出能突破上限的輸入。

```crust
account Budget {
    owner: key,
    agent: key,
    limit: u64,
    spent: u64,

    always spent <= limit;
    always owner == old(owner);
}

instruction spend(budget: mut Budget, agent: signer, amount: u64) {
    require agent == budget.agent;
    require amount > 0;
    require amount <= budget.limit - budget.spent;
    budget.spent = budget.spent + amount;
    ensure budget.spent == old(budget.spent) + amount;
}
```

`crust program` 會逐一檢查 `always` 與 `ensure` 規則。它會證明所有可能的輸入都符合規則，或舉出一個違反規則的反例。這段程式碼節錄自[入門範例](../../examples/programs/agent_budget.crust)。

<a id="crust-for-solanasvm-developers"></a>

<a id="quickstart"></a>

## 快速入門

適用於 Linux 或 macOS，需安裝 Python 3.10 以上版本。無須錢包或 RPC 端點。

```bash
curl -fsSL https://crust.trade/install.sh | sh
crust new solana-program --out my_program.crust
crust program my_program.crust --out-dir build
```

執行後會得到程式、對應的 IDL 和證明紀錄。[`install.sh`](../../install.sh) 只會安裝在目前使用者的帳號下，無須 sudo。若要使用 Lean 規格，請加上 `-s -- --lean`。若要解除安裝，請加上 `-s -- --uninstall`。

如果你已把儲存庫下載到本機，請先自行安裝求解器，再用 `./crust` 執行指令。

```bash
python3 -m pip install z3-solver==5.5.0
./crust new solana-program --out my_program.crust
./crust program my_program.crust --out-dir build
```

| 下一步 | 指南 |
| --- | --- |
| 初次接觸 Solana | [從這裡開始](https://crust.trade/start)、[新手指南](../../docs/beginners-guide.md)、[五分鐘指南](../../docs/FIVE-MINUTES.md)、[快速入門](GETTING_STARTED.zh-TW.md) |
| 熟悉其他區塊鏈 | [從熟悉的鏈開始](../../docs/COMING-FROM.md) |
| 開發應用程式 | [Python 與 TypeScript SDK](../../sdk/README.md) |
| 與 AI 代理協作 | [操作手冊](../../CRUST.md)、[技能檔](../../SKILL.md)，或使用 `https://crust.trade/mcp` 的 MCP 伺服器。伺服器也列出開放中的賞金任務、研究筆記與佐證資料 |

## 可以用 Crust 做什麼

| 目標 | 指令 | 指南 |
| --- | --- | --- |
| 撰寫 Solana 程式並證明其規則成立 | `crust program` | [撰寫程式](../../docs/write-a-program.md) |
| 實作前先用 Lean 4 證明設計符合規格 | `crust prove`、`crust verify` | [工具鏈](../../docs/crust-toolchain.md) |
| 找出或排除 C 函式中的錯誤 | `crust prove-c`、`crust verify-c` | [Crust-C 範例](../../fixtures/crust-c/swap_quote/README.md) |
| 建置 14 種原生 sBPF v3 目標之一 | `crust compile` | [語言與編譯目標](../../docs/language.md) |
| 檢查編譯出的 `.so` 檔 | `crust verify-artifact` | [驗證建置產物](../../docs/verify-artifact.md) |
| 了解各項操作消耗的運算單位 | `crust cu-report`、`crust bench` | [CU 報告](../../docs/cu-report.md)、[效能評測](../../docs/crust-bench.md) |
| 轉換 IDL 並產生用戶端 | `crust idl-import`、`idl-export`、`client-gen` | [IDL](../../docs/anchor-idl.md)、[用戶端](../../docs/client-gen.md) |
| 處理 Rootbit 程式 | `crust rootbit-compile`、`rootbit-audit` | [Rootbit 橋接工具](../../docs/rootbit-bridge.md) |

`crust program` 可以一次完成編譯與證明。若改用其他指令，就得分開執行。證明規格時不會順便編譯，執行 `crust compile` 也只會編譯。

<details>
<summary><strong>各項工作流程如何配合</strong></summary>

<p align="center">
  <img src="../../docs/assets/readme-lanes.svg" alt="三項獨立流程。證明模型：規格、證明、紀錄、驗證。建置並檢查程式：核心、compile、verify-artifact、bench。產生用戶端：ABI 或 IDL、idl-export、client-gen。" width="100%">
  <img src="../../docs/assets/readme-hero.svg" alt="usdc_checkout 規格的 3 項證明義務均已在模型層級證明（3/3）。" width="100%">
</p>

第二張圖以 [`usdc_checkout.crust`](../../chains/demos/usdc_checkout.crust) 為例。Lean 檢查的是規格，這份規格還沒有對應的程式實作。

</details>

## Crust Model Check

若要讓每個 Pull Request（PR）都執行 [Crust Model Check](https://github.com/marketplace/actions/crust-model-check)，請將下列內容存為 `.github/workflows/crust.yml`，並把 `spec` 指向你的檔案。

```yaml
name: Crust Model Check
on: [pull_request]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - uses: Solizardking/Crust@1ff00474c9c938ec1839e149b9ee8eb79171d806
        id: crust
        with:
          mode: check
          spec: specs/payment.crust
      - run: echo "Evidence = ${{ steps.crust.outputs.fidelity }}"
```

這個範例指定了 GitHub Action 要使用的 commit。`check` 成功時會回報 `source-check-only`，不會執行 Lean。這個 Action 也可以編譯規格，或為已建置的程式產生證明。若要取得證明，請安裝 `z3-solver` 並設定 `require-proved: 'true'`。兩個條件缺一不可，否則就算檢查通過，也無法確認程式已通過證明。詳見 [GitHub Action 指南](../../docs/github-action.md)。

**專案裡沒有 Crust 程式碼嗎？** 任何 Solana 儲存庫都能使用 `mode: receipt`，記錄每次執行所建置的內容。無須錢包、金鑰或 RPC。[一步加入專案](../../docs/build-receipt.md#add-it-to-your-repository)。

## 證明涵蓋哪些範圍

每份證明都有適用範圍。下表說明各種檢查能證明什麼，以及哪些部分仍需另外驗證。

| 佐證類型 | 涵蓋範圍 | 未涵蓋範圍 | 範例 |
| --- | --- | --- | --- |
| **程式證明** | Z3 證明編譯出的位元組符合原始碼，且你寫下的每條規則對所有輸入都成立 | 未寫出的規則、運算單位、執行環境 | [撰寫程式](../../docs/write-a-program.md#what-is-proved) |
| **模型證明** | Lean 4 檢查關於規格的命題 | 編譯後的程式 | [x402 結算](../../docs/x402-settlement.md)，19 項證明義務全部成立（19/19） |
| **C 子集證明** | Lean 4 在 Crust 的 C11 模型中檢查 C 函式 | C 編譯器產生的機器碼 | [`swap_quote`](../../fixtures/crust-c/swap_quote/README.md)，找出溢位錯誤並證明修正有效 |
| **位元碼檢查** | Z3 找不到使 ELF 與規格不一致的輸入 | 運算單位、系統呼叫、CPI、執行環境 | 計數器、[兩項金融操作](../../verify/receipts/finance-proofs.json)及未知的操作碼 |
| **特定 ELF 證明** | Lean 4 檢查一個指定的 880 位元組轉帳程式 | 載入器及證明所假設的 sBPF 規則 | [CTC1 轉帳](../../docs/crust-token-native.md) |
| **本機量測** | 在測試用虛擬機器上，以列出的輸入量測運算單位 | 其他輸入、手續費、實際網路行為 | [效能評測](#benchmarks) |

目前尚未驗證編譯器本身。上述檢查都不能取代安全稽核。[佐證目錄](https://crust.trade/evidence)列出每筆結果、適用限制，以及誰曾重跑檢查。

若想了解實際協定的應用，請參閱 [Crust 中的 Solana 協定](../../docs/solana-protocols.md)。其中分別重播 Percolator、Raydium、Token-2022 與 Metaplex 的操作，並與各協定本身的程式碼對照。

<a id="native-solana-compute"></a>

<a id="benchmarks"></a>

## 效能評測

<p align="center">
  <img src="../../docs/assets/readme-bench.svg" alt="平均運算單位，越低越好。代幣轉帳：Crust 95，Pinocchio 127。金融操作：Crust 110.4，Rootbit 139.9。資金池規模為 500K 的 AMM 草案：Crust 73，Rootbit 121。" width="100%">
</p>

下表分別列出成功的代幣轉帳、所有金融測試案例及 AMM 兌換的平均運算單位。每列測的程式和測試資料都不同，請只比較同一列的數字。

| 程式 | Crust | 比較對象 | 結果 | 佐證 |
| --- | ---: | ---: | --- | --- |
| 代幣轉帳 | **95 CU**，880 B | Pinocchio 0.10.2：127 CU，1,688 B | 每個建置版本各測試 147 個案例 | [方法](../../benchmarks/ctc1-pinocchio/README.md) |
| 14 項金融操作 | **110.4 CU**，9,952 B | Rootbit 3.5：139.9 CU，**8,392 B** | 平均值較低。70,267 筆較低、30,401 筆相同、39,332 筆較高 | [驗證紀錄](../../native/receipts/finance-full-14-op-rematch.json) |
| AMM 草案，資金池規模從 500K 到 5T | **73.0 至 174.0 CU**，4,744 B | Rootbit v3.5 候選版：121.0 至 180.2 CU | 771 筆較低、29 筆相同、0 筆較高 | [驗證紀錄](../../native/receipts/draft-amm-802.json) |
| AMM 草案，相同的 800 筆兌換 | **73.0 至 174.0 CU**，4,744 B | Rattle v0.4.0：202.5 至 293.0 CU，6,904 B | 800 筆兌換的用量都較低 | [驗證紀錄](../../native/receipts/draft-amm-same-vm.json) |

引用這些數字時，請留意測試條件。

- **這些數據來自個別程式的本機量測**，無法用來比較整套語言或框架。
- **Crust 在金融操作上的平均用量較低。** 逐項比較 14 項操作，Crust 有 8 項用量較低、1 項持平。其餘 5 項，Rootbit 3.5 比 Crust 少用 0.2 至 1.5 CU，且 Rootbit 的二進位檔較小。詳見 [`BENCHMARK.md`](../../BENCHMARK.md#all-14-finance-operations)。
- **AMM 測試只使用一種用戶端**，即 LiteSVM 0.13.1。[0sumTX](https://github.com/0sumTX/rootbit-amm-replay) 將 Rattle 與 Rootbit 的 AMM 調整為可在此環境執行，雙方量到的數字一致。Rootbit 的二進位檔較小，為 2,392 位元組，Crust 則為 4,744 位元組。

[依資金池規模查看結果](../../benchmarks/draft-amm-802/README.md#results-by-pool-size) · [即時效能評測](https://benchmarks.crust.trade)

## 參與貢獻

你可以透過獨立重播驗證、審查或離線研究賺取賞金。頁首圖卡顯示公開看板的資料，但 GitHub 可能會快取圖片。要查最新狀態，請看即時看板或 API，兩者都會標出更新時間。[貢獻頁面](https://bounty.crust.trade/contribute)列出開放中的名額，以 GitHub 登入後也能查看自己的名額。[BOUNTIES.md](../../BOUNTIES.md) 是儲存庫內的副本。[貢獻者名錄](https://crust.trade/contributors.html)收錄每個人公開成果的連結。網站可能將公開看板資料及 MCP 計時資料傳送至 Axiom。[查看記錄項目](../../docs/crust-axiom.md)。

1. **先提出申請。** 閱讀賞金議題的條款，再留言說明想申請的名額與執行計畫。有些任務還要求你在 GitHub 上為這個儲存庫按 Star 並建立 Fork。請等維護者啟用名額後再動工。每個 GitHub 帳號同時只能有一個進行中的名額，完成工作並通過驗收後才能申請下一個。啟用前就開始的工作不計酬。
2. **提交佐證。** 維護者會審查資料，並在議題中公布驗收結果。
3. **申領賞金。** 請一律使用 [crust.trade/claim](https://crust.trade/claim)  的自動申領表單。維護者不受理私訊申領。累計 100 筆賞金通過驗收是一項里程碑，不代表已開放申領。申領窗口必須等專案擁有者明確公告才會開放。依計畫將於 12 月 29 至 30 日開始分批開放，首批 20 人，下一批 40 人。原本已承諾的日期維持不變。提交申領表單不代表已付款。是否需要 Star 或 Fork，以各名額公布的條款為準。原本可自行決定的，現在仍可自行決定。切勿公開張貼錢包地址、金鑰或助記詞。

通過驗收只表示維護者認可你的工作。即使 PR 已合併，也不代表款項已付。本計畫沒有第三方資金託管。請逐一確認各名額的期限與原訂條款。

**資金計畫。** 維護者正在 Solana 上設定 [Squads](https://squads.so) 多重簽章錢包，計畫存入 50 SOL，用於 Crust 開發及支付賞金。截至本文撰寫時，錢包尚未啟用，餘額為零。官方會先在此處公布地址。請勿相信其他自稱是該錢包的地址，也不要向這些地址匯款。這項計畫不保證付款。

也歡迎參與沒有賞金的程式開發。條款詳見 [CONTRIBUTING.md](../../CONTRIBUTING.md)。

<a id="crust-launchpad"></a>

## Launchpad

[`examples/launchpad/`](../../examples/launchpad/README.md) 是用 Crust 撰寫的實驗性聯合曲線（bonding curve）。[103/103 條規則的驗證紀錄](../../examples/launchpad/results/proof.json)僅適用於指定版本的編譯產物。第 3 輪證明的獨立重現進度記錄在[第 4 輪](https://github.com/Solizardking/Crust/issues/465)。**這個程式未經稽核，嚴禁部署至主網。** 請勿投入資金。[launch.crust.trade](https://launch.crust.trade) 僅供開發網使用。

[Beat this curve](https://crust.trade/competition) 是一項公開競賽，以同一組 20,000 筆交易比較運算單位用量（[規則與參賽作品](../../examples/launchpad/CHALLENGE.md)）。@0sumTX 贏得第 1、2 輪。用第 3 輪固定版本在本機重播時，Crust 暫居領先。運算單位用量的中位數分別為買入 117 CU、賣出 138 CU、領取手續費 78 CU。[第 4 輪](https://github.com/Solizardking/Crust/issues/465)的目標是在保留各項檢查的前提下，將買入用量中位數降至 100 CU 以下。

## 部署

證明、編譯、檢查和效能評測指令都在本機執行，絕不簽署或送出交易。`crust solana` 是例外，可建立金鑰對、申請測試用 SOL，並部署至 EdgeNet、Devnet 或 Mainnet。部署至主網必須加上 `--confirm-mainnet`。原生編譯目標仍在實驗階段，尚未經過稽核，請勿投入真實資金。

<a id="ci-workflows"></a>

## 測試

```bash
python3 -m unittest -q
python3 -m unittest discover -s conformance/tests -p 'check_*.py' -q
```

如需了解測試架構和選用的相依套件，請參閱 [tests/README.md](../../tests/README.md)。各資料夾的用途請見[儲存庫導覽](../../docs/repository-map.md)。相關檔案有變動時，CI 也會執行[金融操作回歸測試](https://github.com/Solizardking/Crust/actions/workflows/finance-regression.yml)、[原生效能測試](https://github.com/Solizardking/Crust/actions/workflows/native-performance.yml)與 [Solana 就緒檢查](https://github.com/Solizardking/Crust/actions/workflows/solana-readiness.yml)。

## 安全性與授權

請依照 [SECURITY.md](../../SECURITY.md) 私下通報安全問題。審查人員可從[稽核指南](../../docs/audit-guide.md)開始。

著作權 © 2026 Solana Clawd。語言與工具採用 [Apache 2.0](../../LICENSES/Apache-2.0.txt) 授權，範圍不含 Crust 名稱、標誌、網站及代管的 Studio 服務。[LICENSING.md](../../LICENSING.md) 說明各項授權範圍。Crust 獨立於 Solana Foundation 與 Solana Labs。

**其他語言：** [English](../../README.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Tiếng Việt](README.vi.md) · [हिन्दी](README.hi.md) · [Bahasa Melayu](README.ms.md)。譯文可能落後於英文原文。
