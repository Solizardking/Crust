# M31 Stale-Market Policy Revision — Reduce-Only & Bounded Liquidation (Local Undeployed Candidate)

**Status:** `PARTIAL` / `REVIEW_PENDING` (new local sBPF ELF compiled & LiteSVM-verified for stale reduce-only + refusals; 10/10 Lean 4.36.0 theorems proved; on-chain `handle_keeper_crank` stale-liquidation trigger wiring, Devnet/ARM64 replay, and hosted CI remain `NOT_RUN`).

> **CRITICAL NOTICE:** The compiled sBPF ELF produced by this patch (`1,442,776` bytes, SHA-256 `00910c148281db850411651a5b66f70a1b6946da4228ecdc789b6dca24c0fcc9`) is a **LOCAL UNDEPLOYED CANDIDATE**. It is **NOT** the deployed Devnet program `65Rem2L4QbPGGZQMw1BYeBYZ4JS9t2P9btsnQq7zwXHC` (`0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63`) and must **not** be deployed without separate explicit owner approval.

---

## 1. Approved Stale-Market Policy (>30s Stale; 30s Freshness Unchanged)

- **30-second freshness rule preserved:** `max_staleness_secs = 30`, `NO_AFTER_HOURS_SLOTS = u64::MAX`. No unsafe expiry is invented.
- **Permitted while stale (>30s):**
  1. `RebalanceReduce` (ix `44` / `0x2c`): strictly reduces `|position|`, never flips sign, never adds exposure; settles at the engine's last fresh accepted `effective_price`.
  2. Bilateral strictly-reducing `TradeNoCpi` (ix `6`): allowed **only** when BOTH `is_strict_reduce_no_flip(pos_a, size_q)` and `is_strict_reduce_no_flip(pos_b, -size_q)` hold (both sides strictly reduce `|position|`, neither opens from 0 nor flips sign).
  3. **Bounded liquidation policy (modeled & proved in Lean 4.36.0; reference-tested):** When stale (>30s), liquidation of an already under-margined account uses the **last fresh accepted price with a conservative confidence haircut** bounded by `haircut_bps <= MAX_CONF_BPS (50 bps)` moving against the liquidated side:
     - Long liquidation mark: `lastFreshPrice * (10000 - haircut_bps) / 10000`
     - Short liquidation mark: `lastFreshPrice * (10000 + haircut_bps) / 10000`
     - *Justification:* Bounding liquidation to the last fresh price within the feed's already-approved `<= 50 bps` confidence band prevents underwater positions from riding out an oracle outage indefinitely while guaranteeing no invented price can liquidate a healthy account or create unbacked value.
- **Strictly refused while stale (>30s), with 0 account bytes changed:**
  - Opens from flat (`0 -> ±k`), increases of `|position|`, sign-flips (`|delta| > |pos|`), `BatchTradeNoCpi`, stale cranks (`OracleStale = 27`), and positive-PnL conversion/withdrawal (`ConvertReleasedPnl` / `LOCKED = 21`).

---

## 2. Pins & Reproduced Verification Results

- **Wrapper base:** `percolator-prog` M27 patched source (`percolator` pin `7a712baa`) + `stale-reduce-policy.patch` (55 lines)
- **Toolchain:** `cargo-build-sbf 4.0.0`, `platform-tools v1.53`, `rustc 1.89.0`; `leanprover/lean4:v4.36.0`
- **Local undeployed ELF:** `1,442,776` bytes, SHA-256 `00910c148281db850411651a5b66f70a1b6946da4228ecdc789b6dca24c0fcc9`
- **Lean 4.36.0 kernel pass:** `10/10` theorems proved, `0` `sorry`, axioms `[propext, Classical.choice, Quot.sound]` only.
- **LiteSVM + policy suite (`test_m31_stale.py`):** `2/2` passed (`32` LiteSVM steps on the new ELF, `max_cu: 228,954`, exact SPL token conservation `2,000,000,000`, all stale refusals verified with 0 bytes changed).

## 3. Explicitly NOT RUN
- On-chain `handle_keeper_crank` sBPF wiring for stale-price haircutted liquidation (currently modeled & proved in `StaleMarketPolicy.lean` and tested in `test_m31_stale.py`; separate wrapper review required before wiring into `v16_program.rs`)
- ARM64/Mac Agave `4.5.2` replay and hosted GitHub Actions CI (billing-locked)
- Any Devnet or Mainnet deployment (`NO-GO`)
