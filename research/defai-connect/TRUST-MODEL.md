# CONNECT C0/C1 — Trust Model & Fail-Closed Boundaries

## 1. Evidence Layer Separation

A verification result in one component is **never** proof of another component's guarantees:

| Layer | What Is Verified in C0/C1 | What Is NOT Verified (Explicit Limit) |
|---|---|---|
| **crustDAS (#1370)** | Deterministic Merkle membership & complete-domain index commitment (`das_index_root`) over replayed SPL/Token-2022 events against an independently supplied `TrustedCheckpointPolicy`. | `das_index_root` is **not** a Solana consensus state root; does not attest live validator finality; does not support native SOL or confidential Token-2022 balances. |
| **Native Stake Adapter** | Explicit `native-account-reference/v1` snapshot checked against genesis/cluster/slot drift, DEFAI-01 lifecycle/authority/lockup rules, and DEFAI-02 integer conservation & position-sum equality. | Fixture/modeled snapshot only; does not query live Solana RPC or prove bank-state consensus. |
| **Percolator M30 (#1351)** | Runtime-clock freshness (`<= 30s`), distinct allowlisted source identities, confidence bound, and 2-source spread quorum. | Labeled `REFERENCE_ONLY`; does not verify cryptographic oracle signatures or commercial redistribution rights. |
| **crust-privacy (#1371)** | Selective-disclosure receipt binding to trusted checkpoint & policy with zero private witness in outputs. | Non-ZK SHA-256 reference model (`is_zero_knowledge: false`); not hiding against brute force and not a production ZK proof system. |
| **Lean 4.36.0 Proofs** | 11 machine-checked theorems over the abstract C0/C1 model (conservation, refusal invariance, replay exclusion, freshness, quorum, cross-cluster, approval binding, dust conservation, conjunctive dimensions). | Does **not** prove compiled sBPF ELF refinement. Python/Crust correspondence is differential testing only. |
| **SQLite WAL Journal** | Atomic `BEGIN IMMEDIATE` commits, hash-chain verification on restart, unchanged state root on refusal or mid-write crash, one-time approval binding. | Local host durability only; not a distributed consensus log. |

## 2. Independent Verification Dimensions

`crust/defai-connect/v1` rejects a single green checkmark. Every envelope reports 8 independent booleans:
- `proof_verified`, `complete_query_verified`, `authorization_verified`, `freshness_verified`, `no_unsupported_fields`, `scope_claims_honest` (all `true` on accepted C1 previews)
- `exact_bytes_verified`: explicitly `false` in C1 offline model mode
- `state_correspondence_verified`: explicitly `false` until consensus-authenticated state proofs exist

Attempting to overclaim `exact_bytes_verified=true`, `state_correspondence_verified=true`, `index_root_is_consensus_root=true`, `source_trust="consensus_authenticated"`, or `is_zero_knowledge=true` causes immediate fail-closed refusal (`SCOPE_OR_RUNTIME_MISMATCH`).

## 3. Schemas That Fail Closed

Every schema fails closed on: wrong `schema_version`, missing/extra unlisted artifact SHA-256, cross-cluster/mixed-genesis mismatch, slot lag > `max_slot_drift`, incomplete coverage (`complete_domain=false`, `gap_count>0`, `complete_holdings=false`), fork/non-monotonic slot, caller-supplied clock timestamp, duplicate/unlisted oracle source, stale price (> 30s), unsupported stake state (`rewards_pool`, `uninitialized`), confidential Token-2022 balances, wrong authority, active lockup, zero/overflow/insufficient amount, position-sum mismatch, replayed invocation/claim/approval, changed policy or preview digest, or any secret-like key/value.

## 4. Evidence Needed to Advance

- **To C2 (LP/AMM + Percolator):** Multi-position conservation ledger closing #777 global sum gap, pinned Raydium/Orca interface specs, local Agave 4.5.2 multi-asset lifecycle with real program account bytes/CU/fees.
- **To C4 Devnet Rehearsal:** Owner Mac ARM64 Agave 4.5.2 reproduction, reviewed program/authority/fees, separate owner approval, fresh owner-controlled Devnet test wallet.
- **To Mainnet:** Independent security & cryptographic audit, complete asset/liability reconciliation, production oracle licensing, upgrade/custody/recovery/incident/rollback controls, legal/compliance review, and explicit owner go/no-go.
