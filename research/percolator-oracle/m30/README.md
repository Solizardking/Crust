# M30 — Proof-Checked Source Identity, Freshness & Multi-Provider Qualification (Offline Slice)

**Status:** `PARTIAL` / `REVIEW_PENDING` (offline `.crust` policy, Lean 4.36.0 kernel proofs, axiom audit, and offline negative-control suite PASS; live multi-RPC provenance capture, compiled sBPF ELF correspondence for `source_policy.crust`, and upstream wrapper integration remain `NOT_RUN`).

**UI/Surface Rule:** Until an authenticated multi-provider source policy passes end-to-end on exact executable code, market UIs must label observed prices as **reference-only / warning** rather than proof-checked live prices.

---

## 1. Source Provenance, Confidence Semantics & Liveness Gaps

| Source | Network | Confidence Interval | Authority / Trust Notes | Observed Liveness vs 30s Cap | M30 Qualification |
|---|---|---|---|---|---|
| Chainlink Devnet (`m28/chainlink-devnet.json`) | Devnet | **Unavailable** (`hasConfidence = false`) | Third-party upgrade authority on store | Devnet test feed; mainnet historical gaps up to **3 min** (> 30s) | **NOT qualified** under `requireConf = true` (refused with `7005`); reference-only |
| Pyth Core / Hermes (`m28/pyth-mainnet.json`) | Mainnet / Devnet | Available (requires `confidence <= 50 bps`) | Wormhole / Pyth receiver verification required | Public Pyth reports observed at **~52s** (> 30s) | Single source alone cannot satisfy 2-class quorum; mainnet liveness gap documented |
| Imperial / Phoenix / Raydium | Mainnet / Devnet | Exchange orderbook / AMM observation | **Not** an authenticated oracle receiver path | Reference / market observation only | Explicitly **reference-only** until authenticated source class exists |

**Production Data Rights:** Commercial/production mainnet redistribution and SLA rights for Pyth Pro/Hermes and Chainlink Data Streams require separate owner licensing review before any mainnet GO decision.

---

## 2. Proof Scope & Axioms (Lean 4.36.0 Kernel Pass)

- **Lean toolchain:** `leanprover/lean4:v4.36.0` (`commit 611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`)
- **Files:** `source_policy.crust`, `SourcePolicy.lean`, `AuditSourcePolicy.lean`
- **Kernel-proved theorems (8/8, zero `sorry`, standard Lean axioms only — audited by `#print axioms`):**
  1. `single_accept_bindings`: accepted single source implies canonical `marketMatches ∧ ownerMatches ∧ feedMatches ∧ receiverVerified`.
  2. `single_accept_fresh_and_monotonic`: `0 < published ∧ published ≤ executionNow ∧ executionNow - published ≤ 30 ∧ lastAccepted < published`.
  3. `single_accept_confidence_required`: when `requireConf = true`, `hasConfidence = true ∧ confidenceE8 * 10000 ≤ priceE8 * 50`.
  4. `single_accept_price_bounds`: `100 ≤ priceE8 ≤ 1_000_000_000_000`.
  5. `quorum_accept_implies_both_valid`: `circuitOpen = false`, both observations pass `singleSourceError`, and `sourceClass` values are nonzero and distinct.
  6. `quorum_accept_deviation_bound`: `|priceA - priceB| * 10000 ≤ min(priceA, priceB) * 100` (≤ 1.00%).
  7. `quorum_canonical_price_bounds`: `1 ≤ canonicalPriceE6 ≤ 10_000_000_000` and exact floor-rounding bounds between `min/100` and `max/100`.
  8. `refusal_never_permits_risk_increase`: open circuit breaker, malformed/stale/unconfident source, or duplicate source class implies `riskIncreasePermitted = false`.

**Explicit Proof Boundary:** Theorems about an abstract verified payload do **not** establish cryptographic signature verification, RPC honesty, compiled sBPF ELF correspondence, or real-world economic oracle truth.

---

## 3. Reproducible Verification Commands

```sh
cd research/percolator-oracle/m30
sha256sum -c SHA256SUMS
mkdir -p /tmp/m30_lean_out
elan run leanprover/lean4:v4.36.0 lean -o /tmp/m30_lean_out/SourcePolicy.olean SourcePolicy.lean
LEAN_PATH=/tmp/m30_lean_out elan run leanprover/lean4:v4.36.0 lean AuditSourcePolicy.lean
rm -rf /tmp/m30_lean_out
python3 -B -m unittest -v test_m30.py
```

## 4. Explicitly NOT RUN
- Multi-RPC finalized provenance capture comparing two independent authorized endpoints
- Native `.crust` → sBPF ELF compilation & LiteSVM/Agave byte-level correspondence for `source_policy.crust`
- Upstream Percolator wrapper integration (isolated for separate review; no live feed switch)
