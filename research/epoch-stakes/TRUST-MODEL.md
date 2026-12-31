# Threat Model & Trust Separation

## 1. Three Distinct Layers (Never Conflated)

| Layer | Function | What It Establishes | What It Does **NOT** Establish |
|---|---|---|---|
| **1. Structural Decode** | `decode_snapshot` | Wire length, header/array offsets, valid empty-previous vs. non-empty bytes | Canonical ordering, exact sum, valid thresholds, owner/PDA, or runtime authenticity |
| **2. Canonical Semantic Validation** | `verify_snapshot` | Exact size & zero padding, count bounds, owner/PDA/epoch context, positive stakes, strict `(stake desc, pubkey asc)` order, no duplicates, `u128`-checked sum == `total_stake`, exact 3 threshold indices, domain-separated digest | That the bytes came from an authentic Solana cluster or consensus-finalized bank |
| **3. Authenticated Runtime Qualification** | Independent replay + authenticated Clock/epoch + genesis/ProgramData provenance | That the stake map matches a verified bank state under pinned protocol rules | Still does **not** authorize live voting or mainnet signing without separate owner gates |

## 2. Explicit Provenance & Verification Classes

Every envelope emitted by `research/epoch-stakes` carries an explicit `provenance_class` and `verification_level` and never promotes one into another:

1. `synthetic` — locally constructed test fixtures (including BS-01/BS-03 and fuzz seeds).
2. `live_rpc_observed` — bytes observed from an RPC endpoint (even at `finalized` commitment, RPC is **not** independent consensus).
3. `independently_replayed` — stake distribution reconstructed from locally replayed accounts/snapshots under pinned Agave semantics.
4. `mathematical_proof` — Lean 4.36.0 kernel-checked theorems over explicit stated assumptions.
5. `executable_refinement` — exact correspondence between a compiled SBF ELF binary and the verified specification (currently **open** for `.crust` -> SBF).
6. `cryptographic_finality_certification` — full consensus/finality proof over cluster genesis and rooted bank hash (currently **open**).

## 3. Threat Model & Fail-Closed Controls

- **Unauthenticated caller inputs:** Never trust caller-supplied cluster genesis, program ID, ProgramData authority, clock/epoch, total stake, or stake weights. Missing or mismatched context fails closed (`unsafe_or_unverified = true`, `valid = false`).
- **No discriminator:** Fixed PDA address + owner are necessary checks, never sufficient proof of authentic state.
- **Permissionless publisher:** Anyone can crank `Update`; completeness holds *only* conditional on a trusted runtime `sol_get_epoch_stake` map and cluster total.
- **Upgrade authority / transitive trust:** If the on-chain program is upgradeable, ProgramData authority and slot-of-deployment must be recorded and verified; an unknown or mutable upgrade authority is flagged in provenance.
- **Epoch crossing, skipped epochs, RPC lag, reorgs:**
  - `SnapshotCache` keys by `(cluster_genesis, epoch, snapshot_digest)` and atomically invalidates active entries on epoch transition.
  - `previous` is isolated behind explicit `allow_previous=True` and must satisfy `previous.epoch + 1 == current.epoch` when non-empty; skipped epochs (`count == 0`) are explicitly labelled unavailable and refused for prior-epoch quorum checks.
  - Stale epoch (`snapshot.epoch < expected_epoch`) or future epoch (`snapshot.epoch > expected_epoch`) fails closed.
- **Bitmap & quorum forgery:**
  - `preview_quorum` requires exact `ceil(count / 8)` bitmap byte length and zero unused high bits.
  - Quorum is **never** inferred from a claimed bitmap alone or from vote-account addresses without an explicit `authorized_voters` mapping and (when enabled) verified Ed25519 signatures over a domain-separated message bound to `(domain, cluster_genesis, epoch, snapshot_digest, message)`.
  - Reaching a stake threshold (`>= 60%`, `> 2/3`, `>= 80%`) is explicitly separated from **consensus finality** (which additionally requires TowerBFT lockouts, fork choice, root ancestry, and protocol-level liveness/safety).
- **No signing or live actions:** All API outputs set `authorization: false` and never return signing commands, private keys, or live vote transactions.
