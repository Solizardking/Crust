# Crust Proof-Oriented Privacy Rings (R0–R3 Research)

> **Independence & Honesty Notice:**
> - Independent Crust research under Apache-2.0 (AI-assisted draft). **Not** an official Helius or Solana Foundation product; no partnership is implied.
> - **Non-production reference model:** R1 uses domain-separated SHA-256 model commitments and `crustDAS` Merkle evidence. A hash of hidden data is **not** zero knowledge. Never treat these receipts as confidential/ZK proofs.
> - **No consensus finality:** `crustDAS` `index_root` is a Crust index commitment, **not** a Solana consensus state root.
> - **Synthetic fixtures only:** Fictional wallets and amounts only. Zero signing, broadcasting, custody, or hosted Helius RPC/API calls.

## Scope Delivered (R0–R3)

- **R0 — Reference & Threat Model:** `TRUST-MODEL.md`, `THREAT-MODEL.md` (including default confidential ring vs custom policy ring matrix and metadata leakage analysis), `SCOPE.json`, `UPSTREAM-PINS.json`.
- **R1 — Offline Proof-Carrying Attestations (`crust_privacy/`):**
  1. `scoped_asset_membership` — reuses `research/crust-das` (`getCrustAssetEvidence`, `TrustedCheckpointPolicy`, completeness & confidential-balance fail-closed rules).
  2. `bounded_balance_threshold` — proves `min_threshold <= amount <= max_bound` over a non-ZK model commitment without disclosing `amount`, `account_id`, or `blinding_nonce`.
  3. `policy_authorization` — deterministic subject/action/asset/budget/expiry/challenge check under trusted runtime clock.
  - Standalone offline verifier (`crust_privacy/verifier.py`, SHA-256 `fc17baf333035acbaa404a304688d6291c364f986b6ef671c0dc9d0907f2af7a`) that rejects secret fields, unexpected fields, tampered claims, stale/wrong-chain roots, and self-authorized checkpoints.
- **R2 — Lean 4.36.0 Verification & Negative Controls (`lean/`, `tests/`):**
  - **12/12** Lean 4.36.0 theorems in `lean/CrustPrivacy/Model.lean` (`CheckAxioms.lean`: standard axioms only, zero `sorry`, zero `native_decide`, cryptographic properties modeled as explicit `CryptoAssumptions` hypotheses).
  - **18/18** Python stdlib unit & defensive negative-control tests (including SQLite WAL interruption & restart recovery, log leakage checks, and confidential Token-2022 fail-closed checks).
- **R3 — Local-Only Read/Verify Agent Tools (`crust_privacy/agent_tools.py`):**
  - `list_proof_types`, `preview_disclosure`, `verify_receipt`, `preview_policy_action` — least-privilege capabilities, mandatory owner approval preview gate, prompt-injection & control-character rejection, resource bounds, zero key material in outputs.

**Deferred (R4–R6):** Local privacy-ring compatibility lab (R4), synthetic financial application previews (R5), and independent cryptography audit / ARM64 + x86-64 release qualification gates (R6) are documented in `SCOPE.json` and require separate owner approval.

## Reproducible Verification Commands

### Linux x86-64 (reproduced in this PR)
```bash
cd research/crust-privacy
python3 -m unittest discover -s tests -v
(cd lean && lake build && lake env lean CrustPrivacy/CheckAxioms.lean)
python3 replay.py
```

### macOS ARM64 (NOT RUN here — run on owner's Mac)
```bash
git fetch origin research/crust-privacy-r0-r3 && git checkout research/crust-privacy-r0-r3
cd research/crust-privacy
python3 -m unittest discover -s tests -v
(cd lean && lake build && lake env lean CrustPrivacy/CheckAxioms.lean)
python3 replay.py
```

## Verified Evidence Hashes (x86-64)
- `crust_privacy/verifier.py`: `fc17baf333035acbaa404a304688d6291c364f986b6ef671c0dc9d0907f2af7a`
- `fixtures/synthetic_vectors.json`: `87ae3b40c1f1caa4e18a8d24683f45250d0101d69b45307751427bb63675fbc8`
- `scoped_asset_membership` receipt: `18b913dab4f6eb5df910502e14726f7d5245afb38505f4749bb16ef4b7a23d80`
- `bounded_balance_threshold` receipt: `0bbb14e50a518d5eeaf7c227f14c4bd4e4069af73eefefe97fc3cb70ff84f16a`
- `policy_authorization` receipt: `e2fca9d8cb82d38767ce1220ed97ff8eea45d79c4bc731d2372808f3f4311ef6`

## License & Contribution Notes
- Apache-2.0 (matching `Solizardking/Crust`).
- AI-assisted research draft; genuine human DCO sign-off and maintainer review required before merge.
