# PO-LIFE-01: Test-Only Local Market Lifecycle Evidence Checklist

Offline, fixture-only evidence pack for **`PO-LIFE-01`** ([Solizardking/Crust#1202](https://github.com/Solizardking/Crust/issues/1202), master wave [#1197](https://github.com/Solizardking/Crust/issues/1197)).

## What Is Included

- [`CHECKLIST.md`](CHECKLIST.md): Stage-by-stage checklist (`init`, `updates`, `deposits`, `positions`, `funding`, `settlement`, `closure`), explicit invariants, source pins, and negative controls.
- [`lifecycle_model.py`](lifecycle_model.py): Deterministic stdlib-only Python state machine modelling all 7 synthetic lifecycle stages and 7 refusal cases.
- [`expected_state_records.json`](expected_state_records.json): Canonical JSON expected-state records with pre/post SHA-256 hashes and invariant checks.
- [`verify_lifecycle.py`](verify_lifecycle.py): Offline parity & SHA-256 checksum verifier.
- [`test_lifecycle.py`](test_lifecycle.py): `unittest` suite covering all stages, invariants, negative controls, and artifact parity.
- [`checksums.sha256`](checksums.sha256): SHA-256 manifest for all package artifacts.

## Scope, Provenance & Non-Claims

- **Separate Provenance Layers:**
  1. **M14 Prepared Fixture (`#1144`):** `research/percolator-oracle/m14/market.json` (`agave_genesis_verified`, `rpc_verified: false` in sandbox) — static genesis & account bytes only.
  2. **M14 Owner ARM64 Simulated Crank (`#1195`):** `research/percolator-oracle/m14/owner-linux-arm64-dec29/` — unsigned RPC simulation (`50,827 CU`, `59.615628 -> 59.493092`, slot `1 -> 2`, no simulation persistence).
  3. **M17 Signed Persistent Canary (`#1196`):** `research/percolator-oracle/m17/owner-linux-arm64-dec29/` — separate signed ephemeral-key localnet crank + ledger restart check.
  4. **PO-LIFE-01 Synthetic Model (this package):** [`lifecycle_model.py`](lifecycle_model.py) & [`expected_state_records.json`](expected_state_records.json) — offline Python fixture state machine anchored to M14's `59.615628 -> 59.493092` values, **not** an Agave RPC or sBPF execution.
- **No Live Execution:** No real funds, wallet signing, Devnet/Mainnet deployment, live oracle feed authentication, or production market readiness is claimed.
- **Manifest Integrity:** [`verify_lifecycle.py`](verify_lifecycle.py) enforces **exact 6 unique manifest files** in [`checksums.sha256`](checksums.sha256) with omission and duplicate rejection controls.
- **Pinned Upstream Base:** `Solizardking/Crust` @ `98ccebb56`.

## Reproduce & Verify

```sh
python3 research/po-life-01-market-lifecycle/verify_lifecycle.py
python3 -m unittest research/po-life-01-market-lifecycle/test_lifecycle.py -v
```

## DCO & AI Disclosure

- Committed with `Signed-off-by: deliremzi80 <201001665+deliremzi80@users.noreply.github.com>`.
- AI-assisted implementation and local verification (`AI-assisted`), reviewed and verified offline before submission.
