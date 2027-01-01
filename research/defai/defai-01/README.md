# DEFAI-01: Native Stake Lifecycle Interoperability (Read-Only)

Offline, deterministic, strictly read-only adapter and local fixture corpus for Solana's native Stake Program (`Stake11111111111111111111111111111111111111`).

## Scope & Boundaries

- **What this delivers:**
  - Pinned official Solana Stake Program & SDK documentation (`SOURCES.md`).
  - Zero-dependency Python 3 read-only stake lifecycle & account-status adapter (`stake_lifecycle.py`).
  - Ten deterministic local JSON fixtures (`fixtures/01_*.json` – `fixtures/10_invalid_cases.json`) covering all four native `StakeStateV2` variants, epoch warm-up/cool-down, lockups, excess reward lamports, and structured error rejection.
  - Automated `unittest` conformance suite (`tests/test_stake_lifecycle.py`) and SHA-256 evidence manifest (`SHA256SUMS`).
- **What this explicitly does NOT do:**
  - No transaction building, signing, broadcasting, delegation, deactivation, splitting, merging, or withdrawal execution.
  - No wallet keys, secrets, credentials, live RPC queries, or network access.
  - No affiliation with Solana Labs, Anza, or the Solana Foundation.
  - Local fixture replay is explicitly separated from live cluster execution.

## Native Stake Lifecycle, Balances, and Authorities

### 1. Account States & Epoch Transitions

A native Solana stake account transitions through four `StakeStateV2` variants:

1. `Uninitialized`: freshly created account holding lamports, no `Meta` or authorities set yet.
2. `Initialized`: `Meta` (`rent_exempt_reserve`, `Authorized`, `Lockup`) is populated; no active delegation. Full balance is withdrawable by the `withdrawer` unless a lockup is in force.
3. `Stake`: delegated to a vote account with `activation_epoch` and `deactivation_epoch` (`u64::MAX` when not deactivating):
   - **`activating`**: during `activation_epoch` (`effective = 0`) and subsequent warm-up epochs while `activating > 0`. Under `NEW_WARMUP_COOLDOWN_RATE` (`0.09` in `solana-program/stake` `interface/src/state.rs:40`), cluster-wide stake activation per epoch is capped at `9%` (`0.09`) of prior-epoch effective cluster stake (legacy `DEFAULT_WARMUP_COOLDOWN_RATE = 0.25` is also supported when explicitly specified in the fixture).
   - **`active`**: `activating == 0` and `observed_epoch < deactivation_epoch`. Full `delegated_stake` is effective and eligible for epoch rewards.
   - **`deactivating`**: `observed_epoch >= deactivation_epoch` while `deactivating > 0`, cooling down under the same per-epoch cluster rate cap.
   - **`deactivated`**: cooldown complete (`effective == 0`, `deactivating == 0`), or `activation_epoch == deactivation_epoch`. Re-delegatable by `staker` or fully withdrawable by `withdrawer` once unlocked.
4. `RewardsPool`: protocol-reserved state; explicitly classified as non-delegatable and non-withdrawable.

### 2. Independently Checked Balance Accounting

Every valid `Initialized` / `Stake` account must satisfy the lamport conservation invariant:

```text
rent_exempt_reserve + delegated_stake + excess_lamports == total_lamports
```

- **`rent_exempt_reserve`**: minimum balance required to keep the stake account rent-exempt while live.
- **`delegated_stake`**: lamports committed to the validator delegation (`0` for `Initialized`).
- **`excess_lamports`**: undelegated lamports (e.g., accrued staking rewards or direct transfers above `rent_exempt_reserve + delegated_stake`).
- **`withdrawable_lamports`**:
  - `0` whenever `lockup.in_force == true` (without custodian intervention).
  - `total_lamports` when unlocked and `Initialized` or `Stake (deactivated)` (full withdrawal / account closure).
  - `excess_lamports` when unlocked and `Stake` is `activating`, `active`, or `deactivating`.

### 3. Stake vs Withdraw Authorities & Lockup

- **`staker`**: may delegate, deactivate, split, merge (subject to matching meta/lockup), and authorize a new `staker`. **Cannot withdraw lamports.**
- **`withdrawer`**: may withdraw unlocked excess or fully deactivated lamports, authorize a new `staker` or `withdrawer`, and (with custodian if locked) close the account.
- **`lockup` (`unix_timestamp`, `epoch`, `custodian`)**: in force whenever `lockup.unix_timestamp > observed_unix_timestamp` OR `lockup.epoch > observed_epoch`. While in force, withdrawals are blocked unless authorized by `custodian`.

## Model-Only Limitations for Lifecycle Estimates

- **Synthetic offline model only:** All warmup, cooldown, effective-stake, and withdrawable-lamport figures produced by `stake_lifecycle.py` are deterministic model-only estimates derived strictly from the fictional local JSON fixtures.
- **No live cluster state:** The adapter does not read the live Solana `StakeHistory` sysvar, real validator vote accounts, or live epoch boundaries. Real warmup/cooldown durations depend on cluster-wide concurrent activations and deactivations across all stake accounts in each epoch.
- **Out-of-scope protocol mechanics:** This read-only model does not deserialize raw bincode account bytes and does not model staking reward accrual, inflation schedules, validator commission or delinquency, slashing, stake split/merge/redelegate instructions, or rent-epoch changes.
- **Not for live operations:** Outputs are research fixtures only and must not be used to make live delegation, withdrawal, or financial decisions.

## AI Disclosure

This submission (adapter code, synthetic fixtures, tests, documentation, and verification notes) was authored with AI assistance and reviewed locally. Every listed verification command (`py_compile`, `unittest`, `--all-fixtures`, and `sha256sum -c SHA256SUMS`) was executed and observed directly, not assumed.

## Reproducible Verification

```bash
python3 -m unittest discover -s research/defai/defai-01/tests -v
python3 research/defai/defai-01/stake_lifecycle.py --all-fixtures
(cd research/defai/defai-01 && sha256sum -c SHA256SUMS)
```
