<!-- SPDX-License-Identifier: Apache-2.0 -->
# MPL-02: Inert Agent Directory Fixtures

Offline synthetic research for [Solizardking/Crust#587](https://github.com/Solizardking/Crust/issues/587) (research track [#585](https://github.com/Solizardking/Crust/issues/585), design proposal [#582](https://github.com/Solizardking/Crust/issues/582)).

This package provides a deterministic local mock directory of fictional agent identities and inert service descriptions, encoded as a native Crust module (`directory.crust`) and cross-checked against independent offline implementations on identical pinned fixtures (`fixtures.json`).

> **Scope notice:** Offline synthetic research only. No actual agent registration, real assets, wallets, credential handling, execution delegation, signing, broadcasting, deployment, payments, or live systems. This is independent open-source research, not an official Metaplex or Solana partnership.

## Pinned Sources & Artifacts

- **Upstream repository:** `https://github.com/Solizardking/Crust` at commit `54f7112abdf0c8fc07a200c3fbe3aa8a4887ad6d` (retrieved `2026-12-25`)
- **Slot / track / design issues:** `#587` (`MPL-02`), `#585`, `#582`
- **External design references (retrieved `2026-12-25`, not vendored):**
  - Metaplex Agent Registry overview: `https://www.metaplex.com/docs/smart-contracts/mpl-agent`
  - Metaplex 014 agent registration: `https://www.metaplex.com/docs/agents/register-agent`
- **Pinned artifact SHA-256 digests (LF-normalized, verified by `replay.py` against `receipt.json`):**
  - `fixtures.json`: `72c60daf4b98a110465a306d6198c548c3889c859f531a6f2925e146cbbef8da`
  - `directory.crust`: `00ec1a3b7eafc4531f2a90cedd70ab8a12492090209663f81ad7d32bae869e6f`
  - `reference_checker.mjs`: `c001ae2705e5600630fd325c2d04e0f2fbf007b55e4281c2baa02eda5104bbf5`
  - `replay.py`: `c4a2279710424ef99c4e776cf2365fddbdc3bbce47c5051134566d5c2d29498b`
  - Generated Python from `directory.crust`: `870da7804c8bac2b48126f0ab3dbe130c2d09c756a1f750f443b847606a294e9`
  - Canonical directory root digest: `cf22076efcf52951823eb53c5b2abab7218684f96a0f878d2c84303182993d5e`
  - Comparison output digest: `e07def8a2f248773e1b59b55459ea867aeac26951eabf61dcb24a661986522fd`

## Reproducible Offline Verification

From the repository root (Python 3.10+, zero external Python or Node packages, zero network calls):

```bash
python3 -B research/crust-metaplex-agents/directory-fixtures/replay.py
```

To enforce that the independent Node.js track is also present and verified:

```bash
python3 -B research/crust-metaplex-agents/directory-fixtures/replay.py --require-node
```

Standalone Node.js reference check (Node 18+, built-in `node:crypto` and `node:fs` only):

```bash
node research/crust-metaplex-agents/directory-fixtures/reference_checker.mjs
```

Tested locally on CPython `3.14.6` and Node.js `v24.22.1`. `replay.py` compares the live run against the committed `receipt.json` by default and exits non-zero on any drift.

## What Is Compared Across Independent Implementations

| Track | Engine / Runtime | Scope Evaluated | Agreement |
| :--- | :--- | :--- | :---: |
| **1. Native Crust Interpreter** | `compiler.interp` on `directory.crust` | Bounded validation, lookup verdicts, service filtering, `grants_authority == false`, 6 seeded mutants | Byte-identical to Track 2, 3, 4 |
| **2. Crust Generated Python** | `compiler.codegen_py` from `directory.crust` | Same `.crust` semantics compiled to checked Python | Byte-identical to Track 1, 3, 4 |
| **3. Clean-Room Python Reference** | Stdlib Python (`replay.py`, zero compiler imports in evaluator) | Full JSON parsing, canonical sorting, key-order invariance, SHA-256 digesting, validation, lookup, filter | Byte-identical to Track 1, 2, 4 |
| **4. Independent Node.js Reference** | Pure ESM JavaScript (`reference_checker.mjs`) | Separate runtime/language full JSON canonicalization, SHA-256, validation, lookup, filter | Byte-identical to Track 1, 2, 3 |

### Fixture & Negative-Control Coverage

- **6 valid fictional agents (`valid_directory`):** cover `active` (4), `deprecated` (1), and `draft` (1) across 4 inert services (`metadata-lint`, `fixture-diff`, `receipt-verify`, `schema-audit`), all asserting `grants_authority == false`.
- **Canonical ordering invariance:** re-ordering records via `shuffled_order_indices` and reversing JSON object key order yields the identical canonical root SHA-256 (`cf22076efcf52951823eb53c5b2abab7218684f96a0f878d2c84303182993d5e`).
- **8 malformed negative fixtures (`invalid_fixtures`):** each breaks exactly one invariant (`err_missing_id`, `err_duplicate_id`, `err_missing_name`, `err_zero_revision`, `err_bad_status`, `err_unknown_service`, `err_non_inert_endpoint` via `https://invalid.example/...`, and `err_digest_mismatch`).
- **13 directory queries:** 6 lookup queries (`active`, hidden/shown `deprecated`, hidden/shown `draft`, unknown miss) and 7 service-filter queries (including wildcard `*`, `active_only`, and unknown service).
- **6 seeded `.crust` negative controls:** each mutates a single guard in `directory.crust` (accepting duplicates, revision 0, `https` endpoints, digest mismatch, leaking `draft` on default lookup, or flipping `grants_authority` to `true`); both Crust backends detect all 6 divergences against the reference output.

## Explicit Limitations & Boundary Gaps

1. **Host projection boundary on Crust tracks:** The current Crust `fn` layer supports `u64`, `bool`, and `str` equality/matching without built-in JSON parsing, dynamic arrays/sets, SHA-256, or URI scheme slicing. For Tracks 1 and 2, `replay.py` projects JSON fields, duplicate-set membership, SHA-256 equality, and endpoint scheme extraction into bounded inputs before calling `directory.crust`. Tracks 3 (Python) and 4 (Node.js) execute those parsing/hashing steps independently end-to-end.
2. **Shared compiler between Tracks 1 and 2:** `compiler.interp` and `compiler.codegen_py` share the Crust parser/typechecker; cross-runtime independence comes from comparing them against Tracks 3 and 4.
3. **Synthetic mock scope only:** Passing these fixtures proves nothing about live Metaplex discovery, on-chain MPL Core registration, network availability, authentication, trust, ownership, or execution permissions. A directory record carries zero authority (`grants_authority == false`).
4. **Scoped test run:** Only the scoped `MPL-02` replay (`replay.py --require-node`) and standalone `reference_checker.mjs` were executed locally; the full repository test suite was not run on this sparse checkout.

## Attribution, License & AI-Assistance Disclosure

- **License:** Original contribution licensed under **Apache-2.0** (compatible with Crust's open-source license in `CONTRIBUTING.md`), committed with Developer Certificate of Origin sign-off (`git commit -s`).
- **Third-party code:** None copied. Zero external dependencies beyond CPython 3.10+ stdlib and Node.js built-ins.
- **AI assistance:** Disclosed transparently — Antigravity (AI coding assistant) assisted with fixture design, implementation, differential verification, and documentation, with author review and DCO sign-off.
