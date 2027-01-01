# DEFAI-02 (#812) — Scope, Delta Matrix, Rounding & Lifecycle Boundaries

## 1. Non-Duplication Delta Matrix (vs `#546`, `#599`, and `STK-01..04`)

This deliverable extends existing Crust stake research without duplicating previously accepted or open STK scope:

| Existing Artifact / Track | What It Already Covers | What `DEFAI-02` (`defai-02-stake-accounting`) Adds (Delta) |
|---|---|---|
| `#546` (`research/crust-stake/stake_model.crust`) | 2 counters (`total`, `delegated`), 3 instructions (`open`, `delegate_units`, `release_units`), 10 Z3 rules. No lifecycle states, no epochs, no rewards, no rounding, no cooldown, no slashing. | Full 5-state lifecycle (`0=Inactive`, `1=Warmup`, `2=Active`, `3=Cooldown`, `4=Withdrawn`), 7 instructions, 85/85 Z3 rules + byte correspondence on a 6,600-byte sBPF v3 ELF. |
| `#599` (`research/crust-stake/money/`) | Split, merge, move, and withdraw rules compared with deployed Stake Program; explicitly states *"Warmup, cooldown, rewards, vote accounts and lockups are left out."* | Explicitly specifies and proves **warmup, cooldown epoch gating (`cooldown_end_epoch`), floor-rounded pro-rata reward accrual with dust tracking, proportional slashing, and monotonic epoch replay exclusion (`once epoch per ledger`)**. |
| `STK-01..04` (proposed track) | Reproducibility of `#546` `stake_model.crust`, reference Stake Program documentation, CU measurement methodology. | Independent native `.crust` accounting contract for reward rounding/dust conservation & slashing lifecycle, independent Lean 4.36.0 abstract theorem suite, and 28-case Python replay + `--check` refusal harness. |

---

## 2. Explicit Rounding, Conservation & Lifecycle Boundaries

### 2.1 Lifecycle State Machine (`status ∈ {0, 1, 2, 3, 4}`)
- `0 (Inactive)` → `begin_warmup` → `1 (Warmup)`
- `1 (Warmup)` → `complete_activation` → `2 (Active)`
- `2 (Active)` → `accrue_reward` / `record_slash` → `2 (Active)`
- `2 (Active)` → `begin_cooldown(cooldown_epochs ∈ [1, 10])` → `3 (Cooldown)` (`cooldown_end_epoch = epoch + cooldown_epochs`)
- `3 (Cooldown)` → `finalize_withdraw(epoch >= cooldown_end_epoch)` → `4 (Withdrawn)` (terminal state; all further transitions fail closed)

### 2.2 Floor Rounding & Dust Conservation
- **Reward accrual (`accrue_reward`):**
  - Requires `active_units > 0`, `reward_budget > 0`, and `pool_total_units >= active_units`.
  - Computes `credit = muldiv(reward_budget, active_units, pool_total_units)` using 128-bit intermediate multiplication and Euclidean floor division (`⌊budget * active / pool⌋`).
  - Explicitly records `dust = reward_budget - credit` in `total_dust_retained`.
  - Proved invariants: `credit <= reward_budget`, `credit + dust == reward_budget`, and `total_rewards_credited + total_dust_retained == total_reward_budget_seen`.
  - When `budget * active < pool`, `credit == 0` and 100% of `reward_budget` is deterministically accounted for as `dust` (no silent value creation or loss).
- **Slashing (`record_slash`):**
  - Requires `slash_bps ∈ [1, 10000]` and `penalty = muldiv(active_units, slash_bps, 10000) > 0` (sub-unit rounding-to-zero slashes are explicitly rejected rather than silently succeeding as no-ops).
  - Moves `penalty` from `active_units` to `slashed_units`, preserving global conservation.

### 2.3 Global Unit Conservation
Across every instruction from creation onward:
```text
inactive_units + warmup_units + active_units + cooling_units + withdrawn_units + slashed_units
  == principal_deposited + total_rewards_credited
```
`principal_deposited` and `authority` are immutable after `open_ledger`.

### 2.4 Monotonic Epoch Replay Exclusion (`once epoch per ledger`)
Every mutating instruction enforces `epoch >= ledger.next_epoch` and advances `ledger.next_epoch = epoch + 1`. Combined with `always next_epoch >= old(next_epoch)`, Z3 proves `once epoch per ledger` on all 6 state-mutating instructions, rejecting replayed or out-of-order epochs.

---

## 3. Explicit Limitations & Non-Goals (Separation of Evidence Layers)

1. **Strictly Offline Fictional Bookkeeping:** No wallets, no live Solana accounts, no real SOL or SPL lamport transfers, no CPIs, no signing, no broadcasting, and no mainnet/devnet deployment.
2. **Not the Solana Stake Program:** This model does not replicate Solana runtime sysvars (`Clock`, `StakeHistory`), validator vote accounts, inflation schedules, lockups, partial deactivation splits, or rent-exemption accounting.
3. **Evidence Layer Separation:**
   - **Native `.crust` + Z3 checked-byte receipt (`build/stake_accounting.proof.json`):** proves that the compiled 6,600-byte sBPF v3 instructions satisfy the 85 written source rules under the Crust compiler's symbolic model.
   - **Lean 4.36.0 (`StakeAccounting.lean`):** independent abstract `Nat` proof of floor-rounding bounds, dust conservation, and lifecycle conservation (12 theorems, `leanchecker` exit 0). It is **not** a formal refinement proof of the compiled ELF bytes.
   - **Python verifier (`verify_defai02.py --check`):** independent deterministic replay of 10 supported multi-step sequences + 18 explicit unsupported-state refusals + SHA-256 manifest + tamper guard.
4. **Unsupported / Out-of-Scope Behavior:** Multi-account pool aggregation, concurrent partial unstaking, dynamic validator commission changes, and on-chain execution are outside this scoped exercise and fail closed.
