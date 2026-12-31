# Crust Privacy Rings — Trust Model (R0–R3)

> **Independence notice:** This is independent Crust research. It is **not** an official Helius or Solana product, and implies no partnership with Helius, Anatoly Yakovenko, or the Solana Foundation.

## Executive Honesty Summary

This directory implements an **offline, non-production reference model** for proof-carrying privacy attestations and local agent verification.

**What this is NOT yet:**
- **NOT a zero-knowledge proof system.** R1 uses SHA-256 domain-separated model commitments. A hash of hidden data is **not** zero knowledge, is **not** computationally hiding against low-entropy preimage search, and does **not** provide cryptographic confidentiality.
- **NOT a deployed privacy protocol.** No Solana program is deployed, no transactions are signed or broadcast, and no real assets or wallets are used.
- **NOT consensus-authenticated chain state.** Reused `crustDAS` checkpoints (`index_root`) are **Crust index commitments** over locally ingested or fixture-replayed state — **not** Solana consensus state roots.

---

## Five-Layer Verification Separation

Every document, receipt, and test in `research/crust-privacy` separates five distinct trust layers so none is ever conflated with another:

| Layer | What It Covers | Status in R0–R3 | What It Does NOT Establish |
| --- | --- | --- | --- |
| **1. Mathematical Theorem** | Lean 4.36.0 proofs in `lean/CrustPrivacy/Model.lean` over the abstract state machine (determinism, refusal preserves state, no authority expansion, no replay, budget bounds, fictional conservation, policy isolation, minimum-disclosure non-interference). | **Verified** (Lean 4.36.0, standard axioms only, zero `sorry`, zero `native_decide`). | Does not prove Python implementation equivalence or cryptographic privacy. |
| **2. Commitment Integrity** | Domain-separated SHA-256 commitments over synthetic fields (`crust-privacy/model-commitment/v1`) and canonical JSON digests for policies and receipts. | **Implemented (reference model)**. | **NOT** zero knowledge; does not hide low-entropy values or resist offline brute-force if commitments are observed. |
| **3. Cryptographic Proof Soundness** | Soundness & zero-knowledge of an actual proof system (e.g., audited Groth16 / Bulletproofs / ElGamal range proofs with verified parameters). | **EXPLICIT ASSUMPTION ONLY** (`CryptoAssumptions` hypothesis in Lean; `non_production_reference_model_v1` in Python). | Not implemented or verified in R0–R3. Required before R4/R6. |
| **4. Implementation Correspondence** | Agreement between the Lean 4.36.0 model and the Python stdlib verifier/state engine. | **Differential edge-case testing only**. | Not a formally verified compiler or proof-carrying extraction. |
| **5. Chain Authentication** | Binding a receipt to an independently supplied `crustDAS` `TrustedCheckpointPolicy` (`genesis_hash`, `cluster`, `checkpoint_slot`, `index_root`, `source_trust_level`, `complete_domain`). | **Verified against caller-supplied policy** (fail-closed on mismatch/staleness/gaps). | `index_root` is a Crust index commitment, **not** Solana consensus finality or RPC-independent chain proof. |

---

## Trust Planes

1. **Public Data Plane:** `crustDAS` indexes public SPL Token / Token-2022 accounts and exposes `getCrustAssetEvidence` receipts. Confidential Token-2022 balances are **never** reconstructed or fabricated; they fail closed.
2. **Local Private Plane:** Owner-controlled local process holds synthetic witness material. Private keys, seed phrases, viewing keys, raw witnesses, and blinding nonces are strictly forbidden in public receipts, logs, agent prompts, and tool outputs.
3. **Proof Plane:** Offline reference model with explicit `limitations` embedded in every receipt. A receipt can never authorize its own checkpoint or policy.
4. **Policy Plane:** Trusted runtime supplies policy digest, allowed actions, and trusted clock (`now_ts`). Caller-asserted timestamps or identities are ignored/rejected.
5. **Source Plane:** Independently supplied `TrustedCheckpointPolicy` required for every verification. Local fixture replay is labeled `fixture_replay`, distinct from RPC observation or consensus-authenticated state.
6. **Audit Plane:** Opt-in, purpose-bound, audience-bound disclosure previews requiring explicit owner approval before any private fact leaves the local plane.
