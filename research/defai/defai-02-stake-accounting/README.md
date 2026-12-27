# DEFAI-02 (#812): Crust Stake Accounting & Proof Receipts

Strictly offline fictional stake bookkeeping, checked-byte proof receipts, Lean 4 abstract conservation reference, and deterministic `--check` replay harness for [Issue #812](https://github.com/Solizardking/Crust/issues/812) (`DEFAI-02`).

> **Research only:** No wallets, live accounts, real SOL, signing, broadcasting, CPIs, or on-chain deployment. Do not treat this scoped model as a Solana Stake Program replacement or deployment certificate.

See [SCOPE_AND_DELTA.md](SCOPE_AND_DELTA.md) for the explicit non-duplication delta matrix against `#546`, `#599`, and `STK-01..04`, plus rounding, conservation, and lifecycle boundaries.

## Pinned Versions & Observed Local Run (2026-12-27 UTC)

| Component | Pinned Version / Hash | Observed Result |
|---|---|---|
| Repository base commit | `9d16364c8d275f1ab769f9cb6db1d36886a05957a` | Clean checkout (`Solizardking/Crust@main`) |
| Crust compiler | `0.1.0`, `compiler_sha256`: `b1eef74c507092b239e5efc691868be360a9d2f5381a7f3ec807530655e41583` | `stake_accounting.crust` compiled to `6,600`-byte sBPF v3 ELF |
| Z3 solver | `z3-solver==5.5.0` | **85/85 rules proved** + source/compiled-byte correspondence (`221` paths, `3,923` queries, `68.1s`) |
| Compiled ELF (not committed) | `elf_sha256`: `9392857bac6d575a5825a539890ac196138673a84bc645c41324178733b8d3b4` | Repeat `--receipt` verification: `MATCHES: proved again, 85 rules, the same 6600 bytes` |
| Lean 4 reference | `Lean 4.36.0` (`611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`) + `leanchecker` | **12/12 theorems** accepted, `leanchecker` exit `0`, axioms limited to `[propext, Quot.sound]` |
| Python replay verifier | `Python 3.12.3` (stdlib only) | **10/10** supported lifecycle sequences + **18/18** explicit unsupported-state refusals + tamper guard + `SHA256SUMS` pass |

## Artifacts

- `stake_accounting.crust` — Primary native `.crust` source (7 instructions, 5-state lifecycle, `muldiv` floor rounding + dust conservation, proportional slashing, `once epoch per ledger`).
- `build/stake_accounting.proof.json` — Checked-byte Z3 proof receipt (`crust/program-proof/v1`, 85/85 rules proved).
- `build/stake_accounting.idl.json` — Generated Anchor-format IDL (7 instructions).
- `StakeAccounting.lean` — Complementary abstract `Nat` Lean 4 proof of floor-rounding intervals, dust conservation, and lifecycle conservation (labeled clearly as abstract reference, not ELF refinement).
- `fixtures/cases.json` — 28 deterministic synthetic test cases (10 supported sequences, 18 explicit refusal cases).
- `verify_defai02.py` — Standalone stdlib `--check` verifier (optional `--reprove` invokes `crust program --receipt`).
- `test_defai02.py` — `unittest` conformance suite.
- `SCOPE_AND_DELTA.md` — Delta matrix vs `#546`/`#599`/`STK-01..04` and explicit limitations.
- `SHA256SUMS` — SHA-256 digests of all committed artifacts.

*(The compiled `.so` ELF binary is intentionally not committed, following `research/defai/fictional-exit-bookkeeping/`; regenerate locally and compare against `elf_sha256` above.)*

## Reproducible Verification Commands

From the repository root:

```sh
# 1. Offline Python replay, refusal suite, tamper test, receipt & SHA256SUMS check (stdlib only)
python3 research/defai/defai-02-stake-accounting/verify_defai02.py --check
python3 -m unittest discover -s research/defai/defai-02-stake-accounting -p 'test_*.py' -v

# 2. Re-compile and verify the checked-byte Z3 proof receipt (requires z3-solver==5.5.0)
./crust program research/defai/defai-02-stake-accounting/stake_accounting.crust \
  --receipt research/defai/defai-02-stake-accounting/build/stake_accounting.proof.json

# 3. Optional: replay the independent Lean 4.36.0 abstract model and kernel-check it
mkdir -p /tmp/defai02-lean
lean -o /tmp/defai02-lean/StakeAccounting.olean research/defai/defai-02-stake-accounting/StakeAccounting.lean
LEAN_PATH=/tmp/defai02-lean leanchecker StakeAccounting
```

## AI Disclosure

AI-assisted drafting and coding tools were used while authoring the specification, `.crust` source, Lean 4 reference theorems, synthetic fixtures, and Python verifier. Every file, compiler proof receipt, Lean theorem, and `--check` verification command was independently executed, audited, and reproduced locally before submission.
