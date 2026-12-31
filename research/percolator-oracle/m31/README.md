# M31 — Populated Percolator Market Lifecycle & Scoped Risk/Conservation Proofs

**Status:** `PARTIAL` / `REVIEW_PENDING` (isolated LiteSVM populated lifecycle with exact M27 ELF and Lean 4.36.0 conservation/stale-risk proofs PASS; upstream Percolator A/B matrix against latest upstream, multi-party liquidation/ADL/shutdown stress suite, and read-bounds correspondence remain `NOT_RUN`).

## 1. Populated Lifecycle Exercised (Isolated LiteSVM, Synthetic Tokens Only)
Using the exact M27 compiled ELF (`1,361,688` bytes, SHA-256 `0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63`):
1. Initialize mint, market, oracle feed config, keeper portfolio, and two funded trader accounts (`100,000,000` synthetic test units each).
2. Crank fresh price -> open long (+2) / short (-2) -> increase (+1 -> +3/-3).
3. Advance 31s stale -> confirm risk-increasing trade (`STALE=27`), reduce-only (`LOCKED=21`), and stale crank (`STALE=27`) are ALL refused with **0 account bytes changed**.
   - *Policy note for owner review:* current M27 wrapper refuses reduce-only (`LOCKED=21`) while stale; owner/reviewer decision is required on whether stale markets should permit reduce-only/liquidation or remain locked.
4. Recover with fresh price -> partial reduce (-1) -> full close (-2) -> withdrawals for both traders -> verify exact SPL token conservation (`held_long + held_short + vault == 200,000,000`).
5. Adversarial negative control: unauthorized rogue signer withdrawal refused with **0 account bytes changed**.

## 2. Lean 4.36.0 Kernel Proofs (7/7 Theorems, Zero `sorry`)
- `RiskConservation.lean` + `AuditRiskConservation.lean` (verified with `leanprover/lean4:v4.36.0`):
  - `deposit_conserves_value`, `withdraw_conserves_value`, `matched_trade_conserves_value`, `matched_trade_zero_sum_positions`, `stale_price_blocks_risk_increase`, `unauthorized_deposit_preserves_state`, `unauthorized_withdraw_preserves_state`.

## 3. Explicitly NOT RUN
- Upstream Percolator engine A/B matrix comparing pin `7a712baa` against freshly fetched upstream
- Multi-party liquidation / ADL / insurance fund depletion / shutdown recovery
- Read-bounds certificate and compiled sBPF byte correspondence for `RiskConservation.lean`
- Hosted GitHub Actions CI (billing-locked)
