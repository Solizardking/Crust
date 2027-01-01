# GOV-04 — Crust × Lean × AnTT Fictional Governance Decision-Table Reproducibility

Evidence package for [Solizardking/Crust#826](https://github.com/Solizardking/Crust/issues/826)
(**GOV-04**, activated for `@mahofmahof` on 2026-12-27, 0.25 SOL or USDC equivalent slot,
deadline 2027-01-06).

> **Research-only scope:** Strictly fictional ballots and offline local reproducibility across
> pinned research tools. No live protocol inspection, no real accounts, no keys, no signatures,
> no transactions, no deployment, no authority changes, and **no production or deployed-bytecode
> equivalence claim**.

---

## 1. Pinned Sources & Tool Versions

| Artifact / Tool | Pin / Measured Value |
| :--- | :--- |
| Research context | `Solizardking/percolator-crust` PR #41 (`b52ebca693586ebba8f1c7ddb6f96cde0b59176f`) |
| `Governance.lean` SHA-256 | `35a0458538a1c00762b6b141ce6e737b3bf3de92da8f49ac9487da9ccd50c764` |
| `Review.lean` SHA-256 | `5d6650ee97a2a3e54375901dd6d15fe7fd4d38e0ffa8257715c2c10548628f6a` |
| Crust repo base commit | `7e95349c7895575dc37572c4212cad14e3a60664` |
| Lean 4 | `Lean (version 4.36.0, x86_64-unknown-linux-gnu, commit 611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9, Release)` |
| Lean kernel checker | `leanchecker Review` (exit `0`, two clean byte-identical runs) |
| AnTT proof assistant | `anthropics/rattle` (`antt`, commit `3237c1496`), `antt check --no-cache` (exit `0`, **185 declarations admitted, 0 rejected, 0 holes**, two clean byte-identical runs) |
| Python | `3.12.3` |

---

## 2. Fictional Decision Table & Cross-Toolchain Results

The fictional model evaluates all **162 combinations** of:
- 3 synthetic committee seats `(a, b, c) ∈ {abstain(0), yes(1), no(2)}³` (`27` ballots)
- `withdrawn ∈ {false(0), true(1)}` (`2` states)
- `now ∈ {9, 10, 11}` against `reviewAfter = 10` (`3` timestamps)

### Baseline Comparison (Matched Cases)

| Toolchain | Cases Evaluated | Matched vs Lean 4.36.0 | Unmatched | Status |
| :--- | ---: | ---: | ---: | :--- |
| **Lean 4.36.0** (`Governance.lean` + `Review.lean` + `DecisionTable.lean` + `leanchecker`) | 162 | 162 / 162 | 0 | `passed` (2 byte-identical runs) |
| **Crust Reference Interpreter** (`compiler.interp` on `governance_decision.crust`, checked `u64`) | 162 | 162 / 162 | 0 | `passed` |
| **Crust → Python Compiled Backend** (`python3 -m compiler compile --target python`) | 162 | 162 / 162 | 0 | `passed` |
| **AnTT Proof Assistant** (`antt check --no-cache antt/GovernanceDecision.antt`) | 162 | 162 / 162 | 0 | `passed` (185/185 decls, 0 holes, 2 byte-identical `--no-cache` runs) |
| **Independent Python Pairwise Oracle** (no `yes_count` sum) | 162 | 162 / 162 | 0 | `passed` |
| **Crust → Lean Backend** (`--target lean` on `fn`-only module) | 0 | — | — | `unsupported_for_fn_module` (`--target lean needs a contract source`) |

**Baseline outcome distribution (162 fictional cases):**
- `withdrawn` (`0`): **81**
- `pendingEndorsement` (`1`): **60**
- `pendingReviewWindow` (`2`): **7**
- `readyForHumanReview` (`3`): **14**

### Explicit Unmatched / Divergence Cases (Negative Mutation Controls)

To verify that our harness detects semantic drift rather than rubber-stamping, both `governance_decision.crust` and `antt/GovernanceDecision.antt` include three controlled mutation variants:

| Mutation Variant | Semantic Change | Unmatched Cases vs Baseline | Exact Boundary |
| :--- | :--- | ---: | :--- |
| `review_ready_strict_window` | `review_after < now` instead of `<=` | **7 / 162** | Endorsed, non-withdrawn proposals at `now == 10` |
| `review_ready_threshold_3` | `yes_count >= 3` instead of `>= 2` | **12 / 162** | Exactly 2-of-3 `yes`, non-withdrawn, `now ∈ {10, 11}` |
| `review_ready_ignore_withdrawn` | Ignores `withdrawn == 1` | **14 / 162** | Endorsed, withdrawn proposals at `now ∈ {10, 11}` |

All 162 rows are published in [`decision_table.csv`](decision_table.csv), full structured verdicts and mutation examples in [`results.json`](results.json), and SHA-256 digests of all **16 required evidence files** in [`evidence_sha256.json`](evidence_sha256.json).

### Enforced Check Coverage (`replay.py --check`)

`replay.py --check` exits `0` **only if every required check passes**:
1. **Complete evidence inventory (16/16 required files):** verifies exact keyset match and SHA-256 digest of `governance_decision.crust`, `DecisionTable.lean`, `antt/{antt-project.json,Lib.antt,GovernanceDecision.antt}`, `decision_table.csv`, `results.json`, and all 9 logs under `logs/` (`lean-version.log`, `governance-lean.log`, `review-lean.log`, `leanchecker.log`, `decision-table-lean.log`, `crust-check.log`, `crust-py-compile.log`, `crust-to-lean.log`, `antt-check.log`).
2. **Pin reconciliation:** enforces exact match of `percolator_crust_pr41_commit` (`b52ebca6...`), `governance_lean_sha256` (`35a04585...`), `review_lean_sha256` (`5d6650ee...`), and `crust_base_commit` (`7e95349c...`) across `README.md` and `results.json`.
3. **Tool verdict gates:** enforces `lean_4_36_0` (`passed`, `leanchecker_exit == 0`, two byte-identical clean runs), `crust_reference_interpreter` (`passed`), `crust_compiled_python_backend` (`passed`), `independent_python_oracle` (`passed`), and `antt_local` (`passed`, `185` admitted, `0` rejected, `0` holes, two byte-identical `--no-cache` runs).
4. **Live offline re-execution:** runs `python3 -m compiler check` + `python3 -m compiler compile --target python`, re-evaluates all **162 unique cases** across Crust interpreter, compiled Python backend, Lean 162-row log (`logs/decision-table-lean.log`), and independent Python oracle, and re-verifies all 3 controlled mutation divergence counts (`7`, `12`, `14`).

---

## 3. Reproducible Offline Commands

### Verify bundled evidence offline (no network, no external clone required)
```bash
python3 research/gov-04-reproducibility/replay.py --check
```

### Build the exact pinned AnTT binary (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`)
```bash
git clone https://github.com/anthropics/rattle.git
git -C rattle checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56
# Rust toolchain is pinned by rattle/antt/rust-toolchain.toml (nightly-2026-08-15, profile minimal)
cd rattle/antt
cargo build --release --locked -p antt -p antt-core
./target/release/antt --version
```

### Full fresh replay from pinned `percolator-crust` PR #41 + local `antt`
```bash
git clone https://github.com/Solizardking/percolator-crust
git -C percolator-crust checkout b52ebca693586ebba8f1c7ddb6f96cde0b59176f
python3 research/gov-04-reproducibility/replay.py \
  --source-dir ./percolator-crust \
  --antt-bin /path/to/antt
python3 research/gov-04-reproducibility/replay.py --check
```

### Standalone AnTT kernel re-check
```bash
antt check --no-cache research/gov-04-reproducibility/antt/GovernanceDecision.antt
```

---

## 4. Scope & Limitations

1. **Fictional & advisory only:** Models synthetic 3-seat ballots and timestamps; it does **not** represent real identities, Squads multisig approvals, wallet custody, or on-chain transactions.
2. **No deployed-bytecode equivalence claim:** Agreement across Lean 4.36.0, Crust (`compiler.interp` + `--target python`), AnTT (`antt check --no-cache`), and the independent Python oracle applies strictly to this isolated fictional decision table — never to deployed Solana/sBPF programs.
3. **Self-contained AnTT representation:** `antt/GovernanceDecision.antt` models the discrete time domain `{9, 10, 11}` as an explicit 3-constructor inductive type `Time` (`t9 | t10 | t11`) with zero external library dependencies so `antt check --no-cache` runs cleanly offline; arbitrary unbounded `Nat` timestamps are outside this finite decision-table check.
4. **Crust `--target lean` backend boundary:** `compiler compile --target lean` currently requires a `contract` declaration (`--target lean needs a contract source`, logged in `logs/crust-to-lean.log`), so the Crust side was verified via `compiler check`, `compiler.interp`, and `--target python`.

---

## 5. License & AI Disclosure

- **License:** Apache-2.0 (matching the repository root `LICENSE`).
- **AI Disclosure:** Prepared with AI assistance by `@mahofmahof` after explicit maintainer activation on issue #826. All Lean 4.36.0 / `leanchecker`, Crust compiler/interpreter, real AnTT (`anthropics/rattle@3237c1496`) `--no-cache` kernel checks, and SHA-256 checksums were executed and verified locally offline.
