# M1 constitution specification and proof boundaries

**Status:** Local verification milestone (M1). Not deployed, not audited externally, no real funds, mainnet no-go.

## Scope & evidence separation

This specification explicitly separates five evidence layers so no single check is mistaken for system-wide soundness:

1. **Lean 4.36.0 source models (`Constitution.lean`, `ConstitutionM1.lean`):**
   - `Constitution.lean` (M0, 6 theorems): preserved verbatim; kernel-checked under Lean 4.36.0 with `#print axioms` audit confirming only standard axioms (`propext`, `Classical.choice`, `Quot.sound`).
   - `ConstitutionM1.lean` (M1, 14 theorems): extends the model with explicit `u64` bounds (`isU64`, `ValidState`, `BoundedProposal`), immutable tool-capability manifests (`AdmissibleTool`), runtime-verified signer identity (`AuthContext.verifiedSigner`), trusted-slot expiry (`ctx.trustedSlot <= p.expiresAt`), budget reservation/reconciliation (`reserve`, `reconcileCommit`, `reconcileRelease`), atomic rejection (`refused_unchanged`), durable restart replay prevention (`no_replay_after_restart`), manifest-bound intent digests (`bindIntent`), and trace-level cap + `u64` safety (`trace_cap_and_u64_bound`).
2. **Crust source & exact-ELF checker (`constitution.crust` via `verify/program.py`):**
   - Proves the compiled 1,552-byte sBPF ELF matches the Crust source meaning and satisfies all 10 written `always`/`ensure` rules under Z3.
   - Explicit limitation (`LIMITS_PROGRAM`): rules not written as `always`/`ensure` are not checked by `verify/program.py`. Negative control `widened_tool_allowlist_without_rule` demonstrates this gap and verifies it is caught by layer 3.
3. **Interface correspondence (`verify_m1.py`):**
   - Structurally verifies alignment between `constitution.crust`'s compiled IDL, account layout, signer requirements, tool allowlist, and immutable `ToolManifest`.
   - This is **not** a mechanized Lean refinement proof of compiled sBPF bytecode.
4. **Local VM execution (`LocalVm` + `manifest_validator.py`):**
   - Enforces manifest-bound intent digests before gate admission and rejects caller-controlled forged digests.
   - `LocalVm` uses synthetic signers with signature verification disabled; it is **not** deployed chain authentication.
5. **Anton-compatible local bundle (`anton_export.py`):**
   - Exports reviewable local bundles (`files/` + `bundle-manifest.json`) with Anton-compatible `content_hash` and statement-identity verification.
   - Offline only: no network submission, no API keys, no paid proving. External submission requires separate explicit owner approval.
