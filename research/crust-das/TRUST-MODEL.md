# crustDAS Trust Model (DAS-0 + DAS-1)

This document separates four distinct security properties that indexers often conflate.
**Do not pretend that hashing an RPC response proves it came from Solana.**

## 1. Four separated guarantees

| Property | What DAS-1 proves | What DAS-1 does NOT prove |
|---|---|---|
| **Index Inclusion / Nonmembership** | A returned asset or absence is committed inside the sealed `primary_root` via a domain-separated SHA-256 sorted Merkle proof. | Does not prove the index itself received authentic Solana consensus state. |
| **Query Completeness** | For `getAssetsByOwner` and `getTokenAccounts` (single filter), left/right boundary inclusion proofs in `owner_index_root` / `mint_index_root` prove no eligible row was omitted or duplicated within the committed index, bound to exact `total`, `limit`, `offset`, and `cursor`. | Does not hold when `gap_count > 0` or `complete_domain == false` (in which case the server fails closed with `-32052 INCOMPLETE_COVERAGE`). |
| **Source Authenticity** | Explicitly labeled per checkpoint: `fixture_replay`, `local_agave_snapshot`, `rpc_observed_unauthenticated`, or `independently_replayed_scoped`. | `consensus_authenticated` is **not** producible in M0. A self-issued Merkle root is a **Crust index commitment**, never a Solana bank hash. |
| **Finality** | Unrooted/fork events are staged separately and never committed to rooted checkpoints. | Does not independently verify Tower BFT / Alpenglow consensus finality. |

## 2. Independent verifier rule

`crust_das/verifier.py` takes an **independently supplied** `TrustedCheckpointPolicy(genesis_hash, expected_cluster, checkpoint_slot, index_root, min_trust_level, max_slot_lag, require_complete_coverage)`.
- It **never** trusts the root carried inside the receipt alone.
- It recomputes `index_root` from `(genesis_hash, schema_version, slot, primary_root, owner_index_root, mint_index_root, prev_checkpoint_root)` and checks equality with `policy.index_root`.
- It checks `request_hash`, `result_digest`, `coverage`, freshness, and every Merkle sibling path.
- Consumer SDK fallback (`CrustDasClient.query_verified(..., allow_unverified_fallback=True)`) **always** returns `verified=False` when evidence is unavailable or fails verification.

## 3. Fail-closed & refusal policies

- **Gaps / incomplete snapshots**: Any recorded `GapMarker` or `complete_domain=False` causes RPC queries to fail closed (`-32052 INCOMPLETE_COVERAGE`) and the verifier to reject when `require_complete_coverage=True`.
- **Same-slot conflicts**: Two rooted events with the same `(pubkey, slot, session_id, write_version)` and different payload digests raise `IndexConflictError` and roll back atomically.
- **Token-2022 confidential transfers**: Extensions `4, 5, 16, 17, 24` never expose a fabricated plaintext balance. Account `amount` is set to `null` (`None`) and `confidential_balance_unavailable=True`.
- **Unsupported Token-2022 extensions**: Explicitly recorded in `unsupported_extensions` and refused when `strict_extensions=True`.
- **Unsupported DAS methods**: All 9 DAS-2/DAS-3/DAS-4 OpenRPC methods return explicit `-32051` errors pointing to `SPEC-COVERAGE.json`.

## 4. Lean 4.36.0 model boundary

`lean/CrustDas/Model.lean` proves 14 kernel-checked theorems in Lean 4.36.0 (zero `sorry`, zero `native_decide`, zero custom axioms).
- Hash collision resistance is stated as an **explicit theorem hypothesis** (`hNodeInj`), not an axiom.
- The Lean model proves properties of the modeled parser bounds, event fold, secondary-index derivation, Merkle step/nonmembership soundness, prefix range soundness & completeness, and canonical pagination.
- Native Python/SQLite equivalence to the model is checked via **differential testing** against `crust_das/reference.py` and `research/lib-02-solana-spl-types/solana_spl_types.py`, not a formally verified Python compiler.
