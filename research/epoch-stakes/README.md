# Crust Epoch-Stakes Verification Layer (research/epoch-stakes)

Independent, proof-oriented, strictly read-only epoch-stake verification layer for the Crust SDK, Observer, Lean client, and offline validator voting qualification.

> **Disclaimer:** Independent research only. This is **not** affiliated with Blueshift or Solana, is **not** production ready, and performs **no** deployments, key creation, signing, real transactions, live votes, or fund movement. All evidence envelopes set `"authorization": false`.

## Scope (S0–S3 + S4 Local Benchmarks)

- **S0 — Reference Contract, License & Threat Model** (`SOURCE-ABI-MATRIX.md`, `TRUST-MODEL.md`, `GAP-LIST.md`):
  - Exact upstream pin comparison (`a14dd59be23ca8c1610836f0a4c4910ffab7b1e6` -> `2db3670bda2de58e4b90d52e513186f20f2ecadd`) and license verification (zero upstream source copied).
  - Complete wire ABI, PDA seeds/bumps, threshold integer semantics, empty/skipped-previous representation, and upstream isolated lab SBF build + 93/93 test receipt.
- **S1 — Strict Independent Read-Only Adapter & `.crust` Module**:
  - `epoch_stakes.crust`: scalar endian, checked offsets, strict order step, and threshold helpers (host/scalar model refinement only — not native SBF execution).
  - `epoch_stakes/schema.py`, `adapter.py`, `reference.py`: versioned read-only API (`decode_snapshot`, `verify_snapshot`, `calculate_thresholds`, `compare_epoch_sets`, `preview_quorum`, `SnapshotCache`) + independent naive reference verifier.
- **S2 — Lean 4.36.0 Kernel Proofs & 10K+ Differential Suite**:
  - `lean/CrustEpochStakes/Model.lean` + `CheckAxioms.lean`: **23/23 theorems** kernel-checked on `leanprover/lean4:v4.36.0` with zero `sorry` and standard axioms only, covering canonical uniqueness, completeness under trusted runtime stake map, exact integer thresholds & monotonicity, offset bounds, bitmap + domain-bound replay refusal under `SignerAuthentic`, and epoch rollover safety.
  - `tests/test_s2_differential.py`: 10,000 deterministic seeded valid/mutated differential cases, 224 byte truncations, 465 threshold boundary pairs, and BS-01 historical replay cases.
- **S3 — Observer / Lean Client / SDK Shadow Integration & Offline Vote-Intent Safety**:
  - `epoch_stakes/shadow.py`: read-only local-replay vs. RPC PDA comparator, multi-RPC conflict & stalled-RPC alerts, honest HTML preview, bounded read-only backoff, and 5 read-only MCP/SDK tools (refusing any write/signing tool).
  - `epoch_stakes/vote_intent.py`: strictly offline unsigned TowerBFT vote-intent engine (doubling lockouts, root progression, fork ancestry, duplicate/equivocation/replay refusal, epoch turnover) backed by a hash-chained `fsync` durable WAL with fail-closed corruption detection.
  - `tower_parity.py` + `agave/`: that tower against Agave's own rule (`solana-vote-program` 4.5.2), after every one of 240,000 made-up votes ([receipt](tower-parity-receipt.json)). It does not cover the 2/3 threshold or the switch proof, which the engine does not have, nor where a slot's ancestors come from: the caller states them.
  - The WAL refuses a record that is cut off. Whole records missing from its end leave a chain that is right in itself, so the engine takes `expected_tip`, a hash that has to be kept somewhere else.
- **S4 — Fair Local Host Benchmarks**:
  - `benchmarks/bench_epoch_stakes.py` & `benchmark-results.json`: matched host decode+verify cold/median/p95/p99 wall-clock and peak memory across `n=10, 100, 1000` (explicitly separated from on-chain SBF `Update` CU).

## Attribution

Builds on merged contributor research in `Solizardking/Crust` (preserving original scopes, rewards, and eligibility unchanged; no new bounties or promises):

- **BS-01** ([#968](https://github.com/Solizardking/Crust/pull/968), issue #949, reconciliation #978): `jefrinmsa` (Jefrin M S A)
- **BS-02** ([#964](https://github.com/Solizardking/Crust/pull/964), issue #950, reconciliation #1143): `lendernode` (lendercode)
- **BS-03** ([#977](https://github.com/Solizardking/Crust/pull/977), issue #951, reconciliation #1023): `tabitha45567-lgtm`

## Reproducible Local Commands

Run from repository root:

```bash
python3 -m unittest discover -s research/epoch-stakes/tests -v
(cd research/epoch-stakes/lean && lake build && lake env lean CrustEpochStakes/CheckAxioms.lean)
python3 research/epoch-stakes/benchmarks/bench_epoch_stakes.py
python3 research/epoch-stakes/replay.py
# optional, with Rust: the tower against Agave's own rule
cargo build --release --locked --manifest-path research/epoch-stakes/agave/Cargo.toml --target-dir /tmp/tower
python3 research/epoch-stakes/tower_parity.py --reference /tmp/tower/release/crust-epoch-stakes-tower-reference
(cd research/epoch-stakes && sha256sum -c SHA256SUMS)
```
