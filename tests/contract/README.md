# Contract layer: one `contract` source -> Anchor, Solidity, Lean model

A file whose first word is `contract` is handled by `compiler/contract.py`. The existing `policy`, `fn` and `spec` grammars are untouched.

    python3 -B -m compiler compile tests/contract/escrow_n1.crust --target anchor      --out lib.rs
    python3 -B -m compiler compile tests/contract/escrow_n1.crust --target solidity    --out EscrowN1.sol
    python3 -B -m compiler compile tests/contract/escrow_n1.crust --target lean        --out EscrowN1.lean
    python3 -B -m compiler compile tests/contract/escrow_n1.crust --target contract-ir --out n1.json
    python3 -B -m unittest tests.contract.test_contract
    CRUST_LEAN="$(elan which lean)" python3 -B tests/contract/check_lean.py tests/contract/escrow_n1.crust tests/contract/obligations_n1.lean

| File | Role |
|---|---|
| compiler/contract.py | grammar, checker, contract IR (`crust/contract-ir/v1`) |
| compiler/contract_interp.py | reference semantics, the oracle for differential traces |
| compiler/codegen_solidity.py | uint64/bool/bytes32; checked helpers revert `ERR_ARITHMETIC` |
| compiler/codegen_anchor.py | state PDA plus one PDA per map entry; `hint_<map>` arguments are re-checked |
| compiler/codegen_lean_contract.py | Lean 4 model; actions as `State -> ... -> Except String State` |

Fixtures: N1 (timed escrow with an arbiter), N2 (role-consistency gate) and N3 (replay-safe attestation bound to deal id, chain id and contract id). All are synthetic.

## What was checked

- 10 unit tests (checker and reference interpreter).
- Two Lean obligations on the N1 model (`obligations_n1.lean`), Lean 4.36.0; a changed obligation is rejected.
- Outside this repository, with the same generator: the Solidity output compiles with solc 0.8.39 and the Anchor output builds with anchor-lang 0.32.2 for sBPFv3. A differential test of 3 x 1,000 random traces matched the reference interpreter on Foundry and LiteSVM. N3 replayed 87/87 steps as real transactions on Solana devnet; N1, N2 and N3 replayed 83/83, 83/83 and 84/84 steps on the peaq agung node via `eth_call`. Traces, receipts and scripts: https://github.com/kevkaseeker-source/solana-peaq-bridge (`phase-c/`, `phase-d/`).

## Not covered

Fidelity is model-level. Lean proofs are about the Lean model, not about the compiled Anchor or Solidity code; equivalence is only as strong as the differential traces. No real token transfer, no real clock (time is an explicit `advance_time` action in traces), the signature check is a boolean input, and nothing is audited.
