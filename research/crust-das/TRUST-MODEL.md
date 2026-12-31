# crustDAS Trust Model (DAS-0 + DAS-1)

This document separates four distinct security properties that indexers often conflate.
**Do not pretend that hashing an RPC response proves it came from Solana.**

## 1. Four separated guarantees

| Property | What DAS-1 proves | What DAS-1 does NOT prove |
|---|---|---|
| **Index Inclusion / Nonmembership** | A returned asset or absence is committed inside the sealed `primary_root` via a domain-separated SHA-256 sorted Merkle proof. | Does not prove the index itself received authentic Solana consensus state. |
| **Query Completeness** | For `getAssetsByOwner` and `getTokenAccounts` (single filter), left/right boundary inclusion proofs in `owner_index_root` / `mint_index_root` prove no row of the committed index was omitted or duplicated, and with `checkpoint_indexes_checked` no eligible account, bound to exact `total`, `limit`, `offset`, and `cursor`. | Does not hold when `gap_count > 0` or `complete_domain == false` (in which case the server fails closed with `-32052 INCOMPLETE_COVERAGE`). |
| **Source Authenticity** | Explicitly labeled per checkpoint: `fixture_replay`, `local_agave_snapshot`, `rpc_observed_unauthenticated`, or `independently_replayed_scoped`. | `consensus_authenticated` is **not** producible in M0. A self-issued Merkle root is a **Crust index commitment**, never a Solana bank hash. |
| **Finality** | Unrooted/fork events are staged separately and never committed to rooted checkpoints. | Does not independently verify Tower BFT / Alpenglow consensus finality. |

## 2. Independent verifier rule

`crust_das/verifier.py` takes an **independently supplied** `TrustedCheckpointPolicy`: genesis hash, cluster, slot, index root, and what its supplier knows about the checkpoint (`checkpoint_trust_level`, `checkpoint_complete`, `checkpoint_indexes_checked`). The root commits to none of the last three, so a receipt that needs them is refused when the policy does not give them.
- It recomputes `index_root` from the receipt's parts and compares it with the policy's.
- It reads the request back from the receipt by the server's own rules, and compares it with the request that was asked (`request=`; the SDK always gives it).
- It proves the row, or the absence, of every account that the answer speaks of, checks the account's bytes against the committed hash, decodes them, and compares the fields with the committed ones.
- For pages it checks the range proof up to both neighbours or the ends of the tree, and each index entry against its row.
- It then **computes the whole answer again** and accepts only the same bytes.
- `toolchain_hashes`, `freshness.journal_offset` and `coverage.earliest_complete_slot` are the server's own words. No proof covers them.

What it cannot see: that an index entry is missing for an account that the primary tree holds. Whoever seals a checkpoint has to compare the indexes with the accounts, as `seal_checkpoint` does, or somebody with all the accounts has to (`audit.audit_checkpoint`). The policy says whether that was done, and without it no list counts as complete. Server and verifier share `projection.py`, `query.py` and `decoders.py`; a mistake there would be made twice, which is why the decoder is compared with the SPL crates and the tests expect answers from a model that uses none of them.

## 3. Fail-closed & refusal policies

- **Gaps / incomplete snapshots**: Any recorded `GapMarker` or `complete_domain=False` causes RPC queries to fail closed (`-32052 INCOMPLETE_COVERAGE`) and the verifier to reject when `require_complete_coverage=True`.
- **Conflicts**: Two rooted events with the same `(pubkey, slot, session_id, write_version)` and different payloads, writes of two sessions to one account in one slot, two rooted blocks in one slot, and a block that is not on the chain of the known ones raise `IndexConflictError`. Nothing of them reaches the journal or the index.
- **Token-2022 confidential transfers**: Extensions `4, 5, 16, 17, 24` never expose a fabricated plaintext balance. Account `amount` is set to `null` (`None`) and `confidential_balance_unavailable=True`.
- **Unsupported Token-2022 extensions**: Explicitly recorded in `unsupported_extensions` and refused when `strict_extensions=True`.
- **Unsupported DAS methods**: All 9 DAS-2/DAS-3/DAS-4 OpenRPC methods return explicit `-32051` errors pointing to `SPEC-COVERAGE.json`.

## 4. Lean 4.36.0 model boundary

`lean/CrustDas/Model.lean`, `TreeSize.lean` and `Consistency.lean` prove 19 kernel-checked theorems in Lean 4.36.0 (zero `sorry`, zero `native_decide`, zero custom axioms).
- Hash collision resistance is stated as an **explicit theorem hypothesis** (`hNodeInj`), not an axiom.
- The Lean model proves properties of the modeled parser bounds, event fold, secondary-index derivation, Merkle step/nonmembership soundness, prefix range soundness & completeness, and canonical pagination.
- Native Python/SQLite equivalence to the model is checked via **differential testing** against `crust_das/reference.py` and `research/lib-02-solana-spl-types/solana_spl_types.py`, not a formally verified Python compiler.
