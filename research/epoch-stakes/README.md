# Crust Epoch-Stakes Verification Layer (research/epoch-stakes)

Independent, proof-oriented, strictly read-only epoch-stake verification layer for the Crust SDK, Observer, Lean client, and offline validator voting qualification.

> **Disclaimer:** Independent research only. This is **not** affiliated with Blueshift or Solana, is **not** production ready, and performs **no** deployments, key creation, signing, real transactions, live votes, or fund movement. All evidence envelopes set `"authorization": false`.

## Scope (S0–S1)

- **S0 — Reference Contract, License & Threat Model** (`SOURCE-ABI-MATRIX.md`, `TRUST-MODEL.md`, `GAP-LIST.md`):
  - Exact upstream pin comparison (`a14dd59be23ca8c1610836f0a4c4910ffab7b1e6` -> `2db3670bda2de58e4b90d52e513186f20f2ecadd`) and license verification.
  - Complete wire ABI, PDA seeds/bumps, threshold integer semantics, empty/skipped-previous representation, and upstream isolated lab test receipt.
- **S1 — Strict Independent Read-Only Adapter & `.crust` Module**:
  - `epoch_stakes.crust`: scalar endian, checked offset, strict ordering, and exact threshold helpers building on BS-01 (`research/bs01/snapshot.crust`). Host/model refinement only — not native SBF executable correspondence.
  - `epoch_stakes/schema.py`, `adapter.py`, `reference.py`: versioned read-only Python adapter (`decode_snapshot`, `verify_snapshot`, `calculate_thresholds`, `compare_epoch_sets`, `preview_quorum`, `SnapshotCache`) plus an independent naive reference implementation for differential testing.
  - Separates **structural decode**, **canonical semantic validation**, and **authenticated runtime qualification**.
  - Reuses `research/lib-02-solana-spl-types` Base58/Pubkey helpers and `evidence/evidence-v1.schema.json` (`solana-evidence/v1`).

## Attribution

This layer builds on merged contributor research in `Solizardking/Crust` (preserving original scopes, rewards, and eligibility unchanged; no new bounties or promises):

- **BS-01** ([#968](https://github.com/Solizardking/Crust/pull/968), issue #949, reconciliation #978): `jefrinmsa` (Jefrin M S A) — `research/bs01` endian/checked offset helpers and synthetic snapshot round-trips.
- **BS-02** ([#964](https://github.com/Solizardking/Crust/pull/964), issue #950, reconciliation #1143): `lendernode` (lendercode) — `research/blueshift-bs02` fictional weight threshold model and Z3/Lean proof methodology.
- **BS-03** ([#977](https://github.com/Solizardking/Crust/pull/977), issue #951, reconciliation #1023): `tabitha45567-lgtm` — `research/bs03` matched synthetic weight-summary benchmark methodology.

## Reproducible Local Commands

Run from repository root:

```bash
python3 -m unittest discover -s research/epoch-stakes/tests -v
python3 research/epoch-stakes/replay.py
sha256sum -c research/epoch-stakes/SHA256SUMS
```
