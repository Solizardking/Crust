# SPEC.md — Agent Budget Reference Job (Crust Software Factory M0)

**Program:** `examples/programs/agent_budget.crust`  
**Hand-written Lean 4 model:** `examples/evidence-set/AgentBudget.lean`  
**Network mode:** `offline` (no wallet, no key, no RPC, no Devnet/Mainnet broadcast)

## 1. Purpose

Record an AI agent's spending against an owner-configured limit. This program maintains an
accounting ledger only; it does not transfer SOL or SPL tokens. Applications must refuse to
execute a payment when the `spend` instruction is refused.

## 2. Named Safety Rules (Executable Z3 Scope)

Compiled sBPF bytes (`agent_budget.so`) are checked by `crust program` against the source
semantics and all 9 written rules:

1. `open`: `ensure budget.spent == 0`
2. `open`: `always spent <= limit (budget: Budget)`
3. `spend`: `ensure budget.spent == old(budget.spent) + amount`
4. `spend`: `ensure budget.limit == old(budget.limit)`
5. `spend`: `always spent <= limit (budget: Budget)`
6. `spend`: `always owner == old(owner) (budget: Budget)`
7. `set_limit`: `ensure budget.spent == old(budget.spent)`
8. `set_limit`: `always spent <= limit (budget: Budget)`
9. `set_limit`: `always owner == old(owner) (budget: Budget)`
10. Bytecode equivalence: every compiled instruction matches the source semantics.

## 3. Hand-Written Lean 4 Model Scope (Separate from Executable Bytes)

`examples/evidence-set/AgentBudget.lean` proves two multi-step theorems about an idealized
`Nat`-based state machine:

- `a_refused_call_changes_nothing`
- `spent_never_passes_the_limit`

**Scope boundary:** Model proofs and program equivalence remain strictly separate. The Lean
theorems prove properties of the hand-written model only; they do not prove equivalence to
the compiled sBPF ELF.

## 4. Local Reference Replay (LiteSVM via `crust_sdk.LocalVm`)

Deterministic fixture transactions verify both accepted paths and refused negative controls:
- Accepted: `open(limit=100)`, `spend(60)`, `spend(40)`, `set_limit(owner, 150)`, `spend(25)`
- Refused: over-limit `spend(50)`, zero-amount `spend(0)`, unauthorized `set_limit` by agent,
  and `set_limit` below current `spent`.

## 5. Explicit Assumptions and Non-Claims

- Automated Z3 and Lean checks are not a human security audit.
- `LocalVm` runs LiteSVM with `sigverify(False)` for offline deterministic replay; it does not
  prove consensus, whole-bank parity, or live Devnet/Mainnet deployment state.
- Passing all M0/M1 gates produces a local `RELEASE_CANDIDATE` bundle only. Signing and
  deployment require separate, explicit human owner approval.
