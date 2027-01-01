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
  - `fixtures.json`: `0b52de2a87412b80bd794c5962b1abea5e98739f0db37611de7865b136b7667c`
  - `directory.crust`: `d745419ec8bc7d4eabb12f0bb6c85fafaa4197999e340faccec07fb4fb406f42`
  - `reference_checker.mjs`: `53f674642d6e2114fe41fea2b36b6898446844cab7e0d1f83dd5b3fbbce3e628`
  - `replay.py`: `4cd7629aa5799d6d048d3820552554ddcc3040f1ac840c551cc0bee2519ad969`
  - Generated Python from `directory.crust`: `30d7e6a27d81f1eed1b01c5be8384ca3614e6f7d169a1733882e63b4bca16b7f`
  - Canonical directory root digest: `76bdc118cb3f5c2d2a7291a809a36d6d72eba9cfa335d1224126743f44b16fbf`
  - Comparison output digest: `80389cc0ea990eaa69cf476073d4531d9b6c00dcc37fc90130424ba76ffdda91`

## Explicit Field & Domain Specification

### Revision Domain (Aligned Across All 4 Tracks)

- **Valid domain:** canonical integer JSON notation in `[1, 1000000]` inclusive (`1 <= revision <= 1_000_000`, e.g., `1`, `42`, `1000000`), excluding booleans (`true`/`false`), strings, non-integral floats, negative integers, `0`, and integers `> 1_000_000`.
- **Canonical JSON lexical scope (boundary note):** the supported fixture domain is **canonical integer JSON notation** only; arbitrary numeric lexical equivalence across JSON parsers (such as IEEE-754 integral float/exponent tokens like `1.0` or `1e0`, which JavaScript `JSON.parse` + `Number.isInteger` accepts as `1` while Python `json.loads` parses as `float` and rejects) is explicitly out of scope and not claimed.
- **Rejection verdict:** every out-of-domain or non-integer `revision` returns `"err_revision_out_of_range"` identically across `directory.crust` (`compiler.interp` and `compiler.codegen_py`), clean-room Python (`replay.py`), and Node.js (`reference_checker.mjs`).
- **Boundary & invalid coverage:** `mock:agent:birch-02` exercises the lower valid boundary (`revision = 1`); `mock:agent:fern-06` exercises the upper valid boundary (`revision = 1000000`); invalid fixtures exercise `0` (`neg_04_zero_revision`), `1000001` (`neg_09_revision_above_max`), `-1` (`neg_10_negative_revision`), `"2"` (`neg_11_string_revision`), and `true` (`neg_12_bool_revision`).

### Validated vs. Descriptive-Only Metadata Fields

| Field | Classification | Behavior in Evaluators & Canonical Digest |
| :--- | :--- | :--- |
| `agent_id` | **Validated** | Must be a non-empty trimmed string and unique across `valid_directory` (`err_missing_id`, `err_duplicate_id`). Included in canonical SHA-256. |
| `display_name` | **Validated** | Must be a non-empty trimmed string (`err_missing_name`). Included in canonical SHA-256. |
| `revision` | **Validated** | Must be an integer in canonical integer JSON notation (no bool/str/float; arbitrary lexical tokens like `1.0`/`1e0` out of scope) in `[1, 1000000]` (`err_revision_out_of_range`). Included in canonical SHA-256. |
| `status` | **Validated** | Must be in `{"active", "deprecated", "draft"}` (`err_bad_status`). Controls lookup/filter visibility. Included in canonical SHA-256. |
| `service_kind` | **Validated** | Must be in `{"metadata-lint", "fixture-diff", "receipt-verify", "schema-audit"}` (`err_unknown_service`). Included in canonical SHA-256. |
| `endpoint` | **Validated** | URI scheme before `"://"` must equal `"inert"` (`err_non_inert_endpoint`). Included in canonical SHA-256. |
| `declared_digest` | **Validated** (when present) | Optional field used on negative fixtures/controls; when non-null, must match computed canonical record SHA-256 (`err_digest_mismatch`). Excluded from the hashed record body itself. |
| `service_summary` | **Descriptive only** | Free-text fictional description. Included in canonical SHA-256 digest (any byte change alters the digest), **not** semantically validated. |
| `capabilities` | **Descriptive only** | List of inert capability tags. Included in canonical SHA-256 digest, **not** semantically validated. |
| `grants_authority` (JSON input) | **Descriptive only** | Readability marker in fixture JSON (included in canonical SHA-256). Evaluators unconditionally emit `grants_authority = false` regardless of input field. |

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
| **1. Native Crust Interpreter** | `compiler.interp` on `directory.crust` | Bounded validation (incl. `[1, 1000000]` revision domain), lookup verdicts, service filtering, `grants_authority == false`, 7 seeded mutants | Byte-identical to Track 2, 3, 4 |
| **2. Crust Generated Python** | `compiler.codegen_py` from `directory.crust` | Same `.crust` semantics compiled to checked Python | Byte-identical to Track 1, 3, 4 |
| **3. Clean-Room Python Reference** | Stdlib Python (`replay.py`, zero compiler imports in evaluator) | Full JSON parsing, canonical sorting, key-order invariance, SHA-256 digesting, validation, lookup, filter | Byte-identical to Track 1, 2, 4 |
| **4. Independent Node.js Reference** | Pure ESM JavaScript (`reference_checker.mjs`) | Separate runtime/language full JSON canonicalization, SHA-256, validation, lookup, filter | Byte-identical to Track 1, 2, 3 |

### Fixture & Negative-Control Coverage (31 Checks + 7 Observed Negative Controls)

- **6 valid fictional agents (`valid_directory`):** cover `active` (4), `deprecated` (1), and `draft` (1) across 4 inert services (`metadata-lint`, `fixture-diff`, `receipt-verify`, `schema-audit`), lower/upper revision boundaries (`1` and `1000000`), and `grants_authority == false`.
- **Canonical ordering invariance:** re-ordering records via `shuffled_order_indices` and reversing JSON object key order yields the identical canonical root SHA-256 (`76bdc118cb3f5c2d2a7291a809a36d6d72eba9cfa335d1224126743f44b16fbf`).
- **12 malformed negative fixtures (`invalid_fixtures`):** each breaks exactly one invariant: `err_missing_id`, `err_duplicate_id`, `err_missing_name`, `err_revision_out_of_range` (`0`, `1000001`, `-1`, `"2"`, `true`), `err_bad_status`, `err_unknown_service`, `err_non_inert_endpoint` (`https://invalid.example/...`), and `err_digest_mismatch`.
- **13 directory queries:** 6 lookup queries (`active`, hidden/shown `deprecated`, hidden/shown `draft`, unknown miss) and 7 service-filter queries (including wildcard `*`, `active_only`, and unknown service).
- **7 seeded `.crust` negative controls (observed catch points verified):** `replay.py` diffs each mutated Crust payload (`compiler.interp` and `compiler.codegen_py`) field-by-field against the reference payload, records exact `observed_catch_points_interp` and `observed_catch_points_codegen` in `receipt.json`, and asserts every mutant hits its exact stated catch point:
  1. `ctrl_01_accept_duplicate_id` -> `invalid_results:neg_02_duplicate_id:verdict(err_duplicate_id->ok)`
  2. `ctrl_02_accept_zero_revision` -> `invalid_results:neg_04_zero_revision:verdict(err_revision_out_of_range->ok)`
  3. `ctrl_03_accept_revision_above_max` -> `invalid_results:neg_09_revision_above_max:verdict(err_revision_out_of_range->ok)`
  4. `ctrl_04_accept_https_endpoint` -> `invalid_results:neg_07_non_inert_endpoint:verdict(err_non_inert_endpoint->ok)`
  5. `ctrl_05_ignore_digest_mismatch` -> `invalid_results:neg_08_digest_mismatch:verdict(err_digest_mismatch->ok)`
  6. `ctrl_06_leak_draft_on_active_lookup` -> `lookup_results:q_04_draft_hidden:verdict(hidden_inactive->found_draft)`
  7. `ctrl_07_false_authority_grant` -> `valid_results:mock:agent:alder-01:grants_authority(False->True)` (plus all 5 other valid records)

## Explicit Limitations & Boundary Gaps

1. **Host projection boundary on Crust tracks:** The current Crust `fn` layer supports `u64`, `bool`, and `str` equality/matching without built-in JSON parsing, signed/non-integer type tags, dynamic arrays/sets, SHA-256, or URI scheme slicing. For Tracks 1 and 2, `replay.py` projects JSON fields, duplicate-set membership, SHA-256 equality, endpoint scheme extraction, and non-negative-integer revision gating (`revision_is_nonneg_int`) into bounded inputs before calling `directory.crust`. Tracks 3 (Python) and 4 (Node.js) execute those parsing, type-checking, and hashing steps independently end-to-end.
2. **Shared compiler between Tracks 1 and 2:** `compiler.interp` and `compiler.codegen_py` share the Crust parser/typechecker; cross-runtime independence comes from comparing them against Tracks 3 and 4.
3. **Canonical integer JSON notation scope (Node.js vs. Python numeric parsing):** Supported fixture inputs use canonical integer JSON notation (e.g., `1`, `1000000`). Arbitrary numeric lexical equivalence across JSON parsers is not claimed: JavaScript `JSON.parse` decodes integral float/exponent tokens such as `1.0` or `1e0` as JS `Number` values accepted by `Number.isInteger`, whereas Python `json.loads` decodes them as `float` and rejects them under `isinstance(v, int)`.
4. **Descriptive metadata fields:** `service_summary`, `capabilities`, and the JSON input `grants_authority` marker are hashed into canonical digests for tamper detection but are not semantically validated; evaluators unconditionally emit `grants_authority == false`.
5. **Synthetic mock scope only:** Passing these fixtures proves nothing about live Metaplex discovery, on-chain MPL Core registration, network availability, authentication, trust, ownership, or execution permissions. A directory record carries zero authority (`grants_authority == false`).
6. **Scoped test run:** Only the scoped `MPL-02` replay (`replay.py --require-node`) and standalone `reference_checker.mjs` were executed locally; the full repository test suite was not run on this sparse checkout.

## Attribution, License & AI-Assistance Disclosure

- **License:** Original contribution licensed under **Apache-2.0** (compatible with Crust's open-source license in `CONTRIBUTING.md`), committed with Developer Certificate of Origin sign-off (`git commit -s`).
- **Third-party code:** None copied. Zero external dependencies beyond CPython 3.10+ stdlib and Node.js built-ins.
- **AI assistance:** Disclosed transparently — Antigravity (AI coding assistant) assisted with fixture design, implementation, differential verification, and documentation, with author review and DCO sign-off.
