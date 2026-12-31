# S0 — Source, License, and ABI Matrix

**Crust `main` baseline:** `a29d065e5a0bc01d59aac9da5b3140abcb6e2c10` (clean working tree)
**Upstream reference repository:** `https://github.com/blueshift-gg/epoch-stakes-program`
**Previous baseline pin:** `a14dd59be23ca8c1610836f0a4c4910ffab7b1e6`
**Current pinned reference:** `2db3670bda2de58e4b90d52e513186f20f2ecadd` (Dec 31, 2026, PR #4 `fast-roll`)

## 1. Exact Diff Between Pins (`a14dd59..2db3670`)

`git diff --stat a14dd59be23ca8c1610836f0a4c4910ffab7b1e6..2db3670bda2de58e4b90d52e513186f20f2ecadd`:
- **44 files changed, +4,711 / -113 lines.**
- **`program/` and `idl/codama.json`: 0 lines changed.** The on-chain program ABI, PDA addresses, account layout, error codes, and instruction discriminators are byte-for-byte identical between both pins.
- **Added / updated components:**
  - `service/` (new Rust crate: `alerts.rs`, `config.rs`, `health.rs`, `http.rs`, `metrics.rs`, `run.rs`, `schedule.rs`, `telegram.rs`, `Dockerfile`) — epoch-boundary watch scheduling, backoff, stalled-RPC health checks, and crank automation.
  - `k8s/` and `.github/workflows/service*.yml` — cluster deployment manifests and CI workflows.
  - `crank/` — updated CLI crank wrapper.
  - `sdk/rust/` — added `cli.rs`, `examples/open_buffer.rs`, expanded `client.rs` and `list.rs`.
  - `sdk/ts/` — expanded `client.ts` and `test/sdk.test.ts`.
  - `scripts/e2e.sh` — extended local end-to-end harness.

## 2. License & Clean-Room Matrix

| Upstream File / Component | Declared License | Standalone `LICENSE` File | Action Taken |
|---|---|---|---|
| `Cargo.toml` (workspace) | `MIT` | Missing (404 / not in tree) | Read ABI only; zero code copied |
| `program/Cargo.toml` | `MIT` | Missing | Independent clean-room implementation |
| `sdk/rust/Cargo.toml` | `license.workspace = true` (`MIT`) | Missing | Built & tested in isolated lab only |
| `crank/Cargo.toml` | `license.workspace = true` (`MIT`) | Missing | Not copied; not executed on network |
| `service/Cargo.toml` | `license.workspace = true` (`MIT`) | Missing | Observability design studied independently |
| `sdk/ts/package.json` | `MIT` | Missing | Read ABI only; zero code copied |

Because no standalone `LICENSE` text file is committed in the upstream repository at `2db3670bda2de58e4b90d52e513186f20f2ecadd`, **no upstream source code is copied into `Solizardking/Crust`**. All Crust code in `research/epoch-stakes/` is independently implemented from the public documented ABI.

## 3. Documented Program & PDA Identifiers

> These are documented identifiers from `program/src/lib.rs` and `program/src/pda.rs`, **not** independently verified live-cluster deployments. Live observation must always verify cluster genesis, executable program account, and upgradeable ProgramData provenance.

| Identifier | Base58 Address | Derivation / Notes |
|---|---|---|
| Program ID | `Stakes3chUwJJn6hX3Ts5oBP9nJCjd6HRRLyFa1mzYH` | `solana_address::declare_id!` |
| `current` PDA | `9rWmn3hLqDRk1o336UPsqCi7hsBys2mAdRcDtMPWDQVa` | Seeds `[b"stake", b"current"]`, canonical bump `255` |
| `previous` PDA | `526DWBGBhZJDnsXDNJGHsroXbtQ9TN82WCNLZN4efk7Y` | Seeds `[b"stake", b"previous"]`, canonical bump `252` |

## 4. Account Wire Layout (Both `current` and `previous`)

No account discriminator exists; fixed PDA address + program owner are necessary but **not sufficient** to establish runtime authenticity.

| Offset | Size (bytes) | Field | Type | Semantics |
|---:|---:|---|---|---|
| `0` | `8` | `epoch` | `u64` LE | Epoch this stake set belongs to |
| `8` | `8` | `total_stake` | `u64` LE | Cluster total epoch stake (equals exact sum of `stakes`) |
| `16` | `2` | `count` | `u16` LE | Entry count `n` (`0 <= n <= 65535`; `MAX_ENTRIES = 65535`) |
| `18` | `2` | `supermajority_index` | `u16` LE | 0-based first index `i` with `3 * cum(0..=i) > 2 * total_stake` |
| `20` | `2` | `ag_slow_index` | `u16` LE | 0-based first index `i` with `5 * cum(0..=i) >= 3 * total_stake` |
| `22` | `2` | `ag_fast_index` | `u16` LE | 0-based first index `i` with `5 * cum(0..=i) >= 4 * total_stake` |
| `24` | `8 * n` | `stakes` | `[u64 LE; n]` | Positive lamport weights, descending |
| `24 + 8*n` | `32 * n` | `addresses` | `[Pubkey; n]` | 32-byte vote account keys, same order as `stakes` |
| `24 + 40*n` | `len - used` | `padding` | `[u8]` | Must be canonical all-zero (`0x00`) bytes |

### Invariants Confirmed from `program/src/state.rs` and `program/src/instructions/update.rs`

1. **Header & entry lengths:** `HEADER_LEN = 24`, `ENTRY_LEN = 40`, `used_len = 24 + 40 * n`, `MAX_ENTRIES = 65535`, `MAX_GROWTH = 10240`.
2. **Index base & bounds:** All three threshold indices are **0-based** `u16` indices into `0..n`. For any non-empty valid snapshot (`n >= 1`, `total_stake > 0`, `sum == total_stake`), every threshold is crossed and `0 <= ag_slow_index <= supermajority_index <= ag_fast_index < n`.
3. **Canonical ordering:** Strict total order `(stake desc, raw_address_bytes asc)`. Strictness rules out duplicate vote account addresses.
4. **Positivity & completeness:** Every entry has `stake > 0` and exact `sum(stakes) == total_stake` without `u64` overflow. Conditional on a trusted runtime `sol_get_epoch_stake` map and cluster total, uniqueness + positivity + exact sum implies set completeness (no staked vote account omitted).
5. **Empty / skipped-previous state:** When an epoch update skips one or more epochs (`stored.count == 0 || stored.epoch + 1 != epoch`), `rotate()` zeroes `previous`'s used region, producing `count == 0`, `epoch == 0`, `total_stake == 0`, all threshold indices `0`, and all bytes `0x00`. Our strict adapter accepts this **only** as an explicitly labelled `empty_previous_skipped` state for `slot_kind == "previous"`, and refuses `count == 0` for `current` or non-zero header/padding bytes when `count == 0`.
6. **Upstream SDK vs. strict adapter:** Upstream `epoch-stakes-sdk` `EpochStakes::decode` checks only length and `n > 0`. It does **not** check canonical zero padding, positivity, ordering, duplicates, exact sum, or threshold indices. Crust's `verify_snapshot` enforces all of them and fails closed.

## 5. Instructions (Fixture Sources Only — Never Executed by Read-Only Adapter)

| Discriminator | Instruction | Accounts | Purpose in Upstream | Crust Adapter Policy |
|---:|---|---|---|---|
| `0` | `Update` | `[current(w), previous(w), address_list]` | Permissionless once-per-epoch write using `sol_get_epoch_stake` & `Clock` | Fixture source only; never invoked |
| `1` | `Grow` | `[payer(s,w), state(w), system_program]` | Create/extend PDA in `<= 10240`-byte steps | Fixture source only; never invoked |
| `2` | `Quote` | `[address_list]` | Read-only simulation returning frozen epoch stakes via return data | Fixture source only; never invoked |

## 6. Isolated Lab Upstream Build & Test Receipt (`2db3670bda2de58e4b90d52e513186f20f2ecadd`)

Executed on Linux `x86_64` (`rustc 1.101.0`, `cargo-build-sbf 4.0.0` / `platform-tools v1.53`, locked `Cargo.lock`):

- **SBF build:** `cargo build-sbf --manifest-path program/Cargo.toml -- --locked`
  - Output: `target/deploy/epoch_stakes_program.so` (`26,000` bytes)
  - SHA-256: `1c91f0e25983ab8fb0b2936c381b9dba53ef3ee0ae039b2c6cbc18d5465ea1f7`
- **Full workspace tests:** `cargo test --locked` -> **93 passed, 0 failed, 0 ignored**:
  - `epoch-stakes-program` unit: `1 passed`
  - `epoch-stakes-program` `tests/idl.rs`: `6 passed`
  - `epoch-stakes-program` `tests/program.rs` (Mollusk): `21 passed`
  - `epoch-stakes-sdk` unit: `9 passed`
  - `epoch-stakes-sdk` `tests/mainnet.rs` (Mollusk): `2 passed`
  - `epoch-stakes-service` unit: `54 passed`

## 7. Related Crust Repositories & PRs Checked

| Item | Status at Baseline | Head / Notes |
|---|---|---|
| `Solizardking/Crust` `main` | Checked | `a29d065e5a0bc01d59aac9da5b3140abcb6e2c10` |
| BS-01 (#968 / #949) | Merged | `research/bs01` — `13/13` combined BS-01/BS-03 tests pass locally |
| BS-02 (#964 / #950) | Merged | `research/blueshift-bs02` — fictional weight model + Z3/Lean methodology |
| BS-03 (#977 / #951) | Merged | `research/bs03` — matched synthetic weight-summary benchmark |
| M0 Draft (#948) | Open | `b5e8bbe0ab` — 59 CU scalar model only (not comparable to full `Update`) |
| CV-14..CV-17 (#1295) | Merged | `research/cv14..cv17`, `research/cv_state_01` |
| CV-17 Vote/Stake (#1330) | Merged | `research/cv17/vote_state_inventory.py`, `stake_activation.py`, 18,138 cases |
| CV-17 Replay (#1286) | Open | `7da8d17d10` — untouched |
| CV-18 Decoder Sep (#1338) | Open | `0a08378642` — untouched |
| CV-LEAN-01 (#1363) | Open | `a16ef42106` — untouched |
