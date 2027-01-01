# BUILD-09: Deterministic Batch Accounting (`batch_accounting`)

An original native `.crust` program modeling a bounded, deterministic, strictly local and fictional batch-accounting ledger (`BatchLedger`), accompanied by a pinned Z3 proof receipt, an independent Python integer reference, synthetic valid/invalid fixtures, negative controls, and a LiteSVM (`LocalVm`) parity harness.

This example tracks numbers only over synthetic records. It does not hold, sign, or transfer real tokens or SOL, and does not contact any network.

## State Model & Invariants

`BatchLedger` stores an immutable batch header (`authority`, `batch_id`, `max_items`, `max_gross`, `fee_bps`) and monotonically updated accounting totals (`item_count`, `credit_count`, `debit_count`, `gross_total`, `credit_gross`, `debit_gross`, `fee_total`, `net_total`, `status`).

- **Bounded capacity**: `1 <= max_items <= 1024`, `max_gross >= 1`, `fee_bps <= 10000`.
- **Sequential ordering**: each `record_credit` and `record_debit` requires `seq == ledger.item_count + 1` and `ledger.status == 0`.
- **Checked fee & remainder conservation**: floor fee `muldiv(gross, ledger.fee_bps, 10000)` and `net = gross - fee`, preserving `fee_total + net_total == gross_total` with zero rounding loss.
- **Reconciliation & sealing**: `seal_batch` transitions `status` from `0` to `1` only when `expected_items`, `expected_gross`, `expected_fee`, and `expected_net` match the accumulated totals.

All **110 / 110** rules (compiled byte equivalence, `ensure` postconditions, and `always` invariants across all four instructions) are formally proved by Z3.

## Pinned Versions

| Component | Version / Pin |
| --- | --- |
| Base repository commit | `bb8edace84e05dfaac88270073c599cc44c765a` |
| Python | `3.13.12` (Windows x86_64) |
| `z3-solver` | `5.5.0` (`5.5.0.0`) |
| `solders` | `0.29.0` |

## Reproducible Local Commands

Run from the repository root:

```sh
python crust check examples/build09-deterministic-batch-accounting/batch_accounting.crust
python crust program examples/build09-deterministic-batch-accounting/batch_accounting.crust --receipt examples/build09-deterministic-batch-accounting/batch_accounting.proof.json
python examples/build09-deterministic-batch-accounting/check.py --verify-receipt
```

See [expected-results.txt](expected-results.txt) for exact expected command outputs.

## Reported Outputs & Artifact SHA-256 Hashes

- **Compiler / Prover**: `110 / 110` rules proved, `4856` bytes sBPF v3 ELF, `0` broken rules, `0` unreachable instructions.
- **Execution Parity**: `6` valid + `20` invalid synthetic scenarios pass with 100% state and error-code parity (`6000`–`6021`) between compiled sBPF (`LocalVm`) and [reference.py](reference.py), plus `4` reference-boundary malformed-input checks and `4` negative controls (`proof_missing_cap_check_refused`, `permuted_sequence_refused_6007`, `planted_reference_mismatch_detected`, `tampered_digest_detected`).
- **Repeat-run Suite SHA-256**: `19fa1aba242b287ed93a6f45b5778815a7e8f953b00313c42b9a2f7fb5a62d49`

| Artifact | SHA-256 |
| --- | --- |
| `batch_accounting.crust` | `de122a29d6e2e8b86b87f1446adb2d67ba567fe5b51edb800249d8cb4cb1e320` |
| `batch_accounting.proof.json` | `185d9355b7aa01b4b4d853fb19dec7d64c31dfb42183f3655da8c9c9a02e59fc` |
| Compiled sBPF ELF (`.so`, ephemeral build) | `dd7bcb5d072a6ce190198a7a3196a68384b696dbee7e1e19a3275774b8cd0683` |
| Canonical IDL JSON (ephemeral build) | `47c3cbedd8ae077200a1d8d27d738d5f087d4ab0d59ac2a73876cd2c53f3e5d7` |
| `reference.py` | `141a1932934ace42dad8cffaf6ab4ce1302f6545bf337ee17c4c189aec759e78` |
| `fixtures.json` | `4f258362c352ac72250975519ac8438e2caf3edb0ee0f7b35ee823718d060699` |
| `check.py` | `e6418266b5fbf8e7f79247ab147ddd46e4c4097b071a61b17e90eff9563d10d9` |

## What Was Not Run or Proved (Limits)

| Item | Status | Notes |
| --- | --- | --- |
| Lean 4 theorem (`lean/Once.lean`, `elab`) | Not run | No Lean toolchain installed locally; verification uses the `crust program` Z3 pipeline. |
| Live Solana RPC / devnet / mainnet deploy | Not run | Strictly local synthetic fixtures in `LocalVm` (LiteSVM) with signature verification disabled (`with_sigverify(False)`). |
| Real tokens, SOL transfers, or wallets | Not applicable | Accounting-only program over fictional integers. |
| Compute limits, loader, runtime upgrades | Not modeled | Z3 proofs assume the Crust prover, Z3 5.5.0, and the Solana runtime behave as modeled. |
| Arbitrary-length batch arrays | Out of scope | Bounded sequential item recording (`max_items <= 1024`) in a fixed-size account rather than dynamic lists. |

## License & AI Disclosure

- **License**: Covered under `Apache-2.0` via repository `REUSE.toml` (`examples/**`).
- **AI Assistance Disclosure**: Authored and verified with AI coding assistance under `@llarkss`.
