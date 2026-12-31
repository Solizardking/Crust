# PO-LIFE-01: Test-Only Local Market Lifecycle Evidence Checklist

> **Scope:** Offline, fixture-only evidence checklist for local market lifecycle stages (`init`, `updates`, `deposits`, `positions`, `funding`, `settlement`, `closure`). Derived from pinned M14/M15/M17 localnet artifacts (`Solizardking/Crust` @ `98ccebb56`) and verified against the synthetic state machine in [`lifecycle_model.py`](lifecycle_model.py). **No live transactions, real funds, wallet signing, or Devnet/Mainnet claims.**

## Source Pins & Provenance Separation

| Artifact / Pin | Value | Provenance / Status |
| --- | --- | --- |
| Upstream repo & base commit | `Solizardking/Crust` @ `98ccebb56` | `pinned_upstream` |
| Master / Bounty issues | `#1197` / `#1202` (`PO-LIFE-01`) | `pinned_upstream` |
| M14 prepared fixture & genesis (`#1144`) | `research/percolator-oracle/m14/market.json` (`agave_genesis_verified`, `rpc_verified: false` in sandbox) | `prepared_fixture_only` |
| M14 owner ARM64 simulated crank (`#1195`) | `research/percolator-oracle/m14/owner-linux-arm64-dec29/` (unsigned RPC simulation: `50,827 CU`, `59.615628 -> 59.493092`, slot `1 -> 2`, no simulation persistence) | `owner_simulated_crank_reported` |
| M15 & M17 localnet canary (`#1196`) | `research/percolator-oracle/m15/` & `m17/owner-linux-arm64-dec29/` (separate signed ephemeral-key crank + ledger restart) | `owner_signed_canary_reported` |
| M14 Percolator Program ID | `5oEzAP4izB65uRm2yDAEf9oALGwHpWkDfyKb8zBY3euC` | `pinned_upstream` |
| M14 Market-Group / Portfolio | `5sAHJgXjaUPK3X1YQWV9x2ZvaS9VVaS3ENzFCNE8nzDu` / `5zzsbHTkm4ymKhWZH78zXn7T4kZtqhogMCKZK8KLHesK` | `pinned_upstream` |
| M14 SOL/USD Fixture & Genesis | `7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE` / `6RXq32uCupnpPhrqgQYHZrcnYXDk3XCtLu4mMGrs98db` | `pinned_upstream` |
| M14 Wrapper ELF SHA-256 | `6afacadef4b755f04fa209030b0874c3e9dd9cdf77a611c7f07ef641e613df9d` | `pinned_upstream` |
| Lifecycle expected-state trace | [`expected_state_records.json`](expected_state_records.json) (not an Agave RPC/sBPF execution) | `synthetic_offline_model` |

---

## Global Invariants (Checked at Every Stage)

1. **Collateral Conservation:** `vault_balance_e6 == sum(account.collateral_e6 for all accounts)`
2. **Zero-Sum Open Interest:** `sum(account.position_qty_e6 for all accounts) == 0`
3. **Non-Negative Collateral:** `account.collateral_e6 >= 0` for every account
4. **Closure Purity:** If `closed == True`, then `vault_balance_e6 == 0` and every `account.position_qty_e6 == 0`

---

## Stage-by-Stage Lifecycle Checklist

### 1. `init` — Local Market Initialization
- [x] **Preconditions:** Non-empty local fixture authority; strictly positive initial mark/oracle price (`59_615_628` e6 from M14 baseline); isolated localnet genesis only.
- [x] **Expected Transition:** `stage = "init"`, `slot = 1`, `oracle_price_e6 = 59_615_628`, `vault_balance_e6 = 0`, `closed = False`.
- [x] **Negative Control (`neg_init_zero_price`):** Reject `initial_price_e6 <= 0`.

### 2. `updates` — Oracle / Price Refresh
- [x] **Preconditions:** Market open (`closed == False`), `signer == authority`, monotonic slot (`new_slot >= state.slot`), `new_price_e6 > 0`.
- [x] **Expected Transition:** `slot` advances (`1 -> 2`), `oracle_price_e6` updates (`59_615_628 -> 59_493_092`), matching M14/M15's observed localnet target transition (`59.615628 -> 59.493092`).
- [x] **Negative Control (`neg_update_unauthorized`):** Reject oracle update from non-authority signer.

### 3. `deposits` — Synthetic Collateral Deposit
- [x] **Preconditions:** Market open (`closed == False`), `amount_e6 > 0`.
- [x] **Expected Transition:** Trader `collateral_e6` and `vault_balance_e6` increase by identical `amount_e6` (`20_000_000` each for `alice` and `bob`; vault = `40_000_000`).
- [x] **Negative Control (`neg_deposit_non_positive`):** Reject `amount_e6 <= 0`.

### 4. `positions` — Zero-Sum Position Match
- [x] **Preconditions:** Market open, fresh oracle (`slot - oracle_slot <= 30`), distinct counterparties, `qty_e6 > 0`, both accounts satisfy initial margin (`>= 10%` of notional).
- [x] **Expected Transition:** `alice` takes `+2_000_000` (long) and `bob` takes `-2_000_000` (short) at `entry_price_e6 = 59_493_092`; net open interest remains `0`.
- [x] **Negative Controls:**
  - `neg_position_insufficient_margin`: Reject oversized position (`10_000_000` units exceeding `10%` margin).
  - `neg_position_stale_oracle`: Reject position match when `slot - oracle_slot > 30`.

### 5. `funding` — Zero-Sum Funding Accrual
- [x] **Preconditions:** Market open, monotonic slot (`new_slot >= state.slot`).
- [x] **Expected Transition:** `cum_funding_e6` advances by `50_000` at `slot = 10`; `alice` (`+2_000_000`) pays `100_000` and `bob` (`-2_000_000`) receives `100_000` (`19_900_000` vs `20_100_000`); vault remains `40_000_000`.
- [x] **Invariant Check:** Funding transfers sum to `0` across counterparties; vault balance unchanged.

### 6. `settlement` — Mark-to-Market Settlement & Full Withdrawal
- [x] **Preconditions:** Market open, `settle_price_e6 > 0`, counterparty positions sum to `0`.
- [x] **Expected Transition:** Settling at `60_493_092` (`+1.00/unit` from `59_493_092`) realizes `+2_000_000` for `alice` (`21_900_000`) and `-2_000_000` for `bob` (`18_100_000`), zeroes both positions, then withdraws all `40_000_000` back out (`vault_balance_e6 = 0`).
- [x] **Invariant Check:** `21_900_000 + 18_100_000 == 40_000_000` before withdrawal; all balances and positions `0` after withdrawal.

### 7. `closure` — Market Closure
- [x] **Preconditions:** `signer == authority`, `closed == False`, zero open interest across all accounts, `vault_balance_e6 == 0`.
- [x] **Expected Transition:** `stage = "closure"`, `closed = True`.
- [x] **Negative Controls:**
  - `neg_closure_open_interest_or_vault`: Reject closure while positions or vault balance remain non-zero.
  - `neg_post_closure_deposit`: Reject any mutation (`deposit`) after `closed == True`.
