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
  - Standalone offline verifier (`crust_privacy/verifier.py`, SHA-256 `bf07dd066bc8e22c99dff862ba70132aba6dbfd3709f6ecc420f9d66bfc8cc86`) that rejects secret fields, unexpected fields, tampered claims, stale/wrong-chain roots, and self-authorized checkpoints.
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
- `crust_privacy/verifier.py`: `bf07dd066bc8e22c99dff862ba70132aba6dbfd3709f6ecc420f9d66bfc8cc86`
- `fixtures/synthetic_vectors.json`: `21e9810dfd70746f7bd1394a0ffd9aa9466e0a25e8584b97fd425ed115f75c68`
- `scoped_asset_membership` receipt: `f4d84d840a01abcec16e2ef75df59bf9019cb5e7f8954b0dffa083f412ea8257`
- `bounded_balance_threshold` receipt: `39688be8d578f6fc2e26c30d540ce78c6124c9a522a31264fbba5d06c38a0767`
- `policy_authorization` receipt: `3efdf89931df0e87f6d247e8ca0d65c2a9170cf441537001d81eb7422a973834`

These are the values with crustDAS receipts v2. The record made with v1 is kept in `receipt.json` and
`fixtures/synthetic_vectors-das-v1.json`; a v1 receipt is now refused, because its verifier could be deceived.

## License & Contribution Notes
- Apache-2.0 (matching `Solizardking/Crust`).
- AI-assisted research draft; genuine human DCO sign-off and maintainer review required before merge.
