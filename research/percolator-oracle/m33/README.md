# M33 — Proof Passports for `percolator.crust.trade` (Draft — Not Deployed)

**Status:** `PARTIAL` / `REVIEW_PENDING` (deterministic schema `crust/percolator-proof-passport/v1`, canonical SHA-256 digest, independent validator, semantic guards, and mutation test suite PASS; live `percolator.crust.trade` deployment is **NOT** executed and requires explicit owner approval).

## 1. What a Proof Passport Guarantees — and Does Not Guarantee
- **Provides:** A deterministic, tamper-evident JSON evidence record binding an `oracle_observation` or `market_transition` to its exact `program_elf_sha256`, `abi_version`, `source_identities`, `policy_id`/`policy_sha256`, `slot`/`commitment`, `checked_claims`, and mandatory `evidence_limits`.
- **Does NOT provide:** A blanket certification, economic oracle truth guarantee, or mainnet authorization (`is_blanket_certification` is strictly enforced to `false`, and `mainnet` live execution is refused).
- **Explicit status separation:** `verified_scoped`, `reference_only`, `stale`, `unavailable`, `unqualified`, `unsupported`. Any source with `confidence_available: false` is refused `verified_scoped` under `require_confidence: true`.

## 2. `percolator.crust.trade` UI Contract (No-Deploy Draft)
- Read-only evidence panel consuming `crust/percolator-proof-passport/v1` records validated client-side via canonical SHA-256 digest.
- No fake balances, no mock quotes labeled live, no mainnet buttons, no official Solana logo (Solana purple-to-green gradient only), dark theme, single-claw Clawd mascot per owner branding rule.
- Devnet Chainlink observations render with an explicit **`REFERENCE_ONLY`** badge until a multi-provider confidence-checked source policy passes on exact executable code.

## 3. Reproducible Verification Commands
```sh
cd research/percolator-oracle/m33
python3 -B -m unittest -v test_passport.py
sha256sum -c SHA256SUMS
```
