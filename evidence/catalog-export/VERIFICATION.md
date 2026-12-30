# Verification record

**Scope:** IMP-GP-02 — deterministic offline export for fictional catalog evidence labels and public source citations only.

**Base revision used for public source pins:** `fb42a3107ad24c966e8c2e6989fc271030635550`.
**Runtime used for the recorded checks:** Python 3.12.10 on Windows PowerShell.

## Acceptance checklist

- [x] Separate, versioned JSON Schema for catalog labels; the existing `solana-evidence/v1` record schema is unchanged.
- [x] Canonical ordering for records and citations, stable UTF-8 JSON serialization, and committed golden export files.
- [x] Exact public Git commit links, source file SHA-256 metadata, and line locators for all three sample citations.
- [x] Offline manifest containing the payload filename, exact byte count, payload SHA-256, record/source counts, and pinned source references.
- [x] CLI verification checks canonical bytes, payload checksum, source-pin manifest equality, and tamper detection.
- [x] CLI rejects reversed line ranges and empty GitHub path segments; locator length is capped at 140 characters consistently with both schemas.
- [x] Cross-field revision equality and export-wide identifier uniqueness are documented and covered by semantic regression tests.
- [x] Synthetic fixtures only; no live records, network access, market signals, financial calculations, API integration, signing, deployment, or trading code.
- [x] Limitations documented in `README.md`; AI assistance disclosed in `AI-DISCLOSURE.md`.
- [x] Initial independent maintainer replay recorded, including the four follow-up findings; final review of the corrected follow-up and scoped acceptance remain pending. See `INDEPENDENT-REVIEW.md`.
- [x] Contributor DCO sign-off — recorded in the contribution commit using `git commit -s`; the commit trailer identifies the contributor as Abbas Shiri.

## Commands and results

| Command | Result |
| --- | --- |
| `python -m unittest tests.test_catalog_evidence_export -v` with `jsonschema==4.25.1` available | 15 tests passed, including full Draft 2020-12 schema checks, rejection of malformed URLs by both schemas, CLI-level refusal of reviewed invalid cases, socket blocking during export/verify, reversed-range rejection, locator boundaries, URL/revision mismatch, unique IDs, and byte-for-byte golden comparisons. Without the optional schema dependency, this one engine-backed test is skipped; the remaining 14 standard-library tests still run. |
| `python scripts/catalog_evidence_export.py export --input evidence/catalog-export/fixtures/input.json --out-dir evidence/catalog-export/expected` | Exported 2 records and 3 sources. |
| `python scripts/catalog_evidence_export.py verify --payload evidence/catalog-export/expected/catalog-evidence.json --manifest evidence/catalog-export/expected/manifest.json` | Verified 2 records and 3 sources. |
| `python -m json.tool evidence/catalog-export/catalog-evidence-v1.schema.json` and `...catalog-evidence-manifest-v1.schema.json` | Both schemas parse as valid JSON; the focused tests compile both matching URL patterns, check identical locator limits, and verify malformed paths do not match. |
| Node.js ECMAScript regex smoke test | Both schema URL patterns accepted valid `/blob/` and `/tree/` links and rejected seven malformed variants (empty segments, query, fragment, whitespace, and trailing slash); locator pattern and 140-character limit checks passed. |
| Full JSON Schema Draft 2020-12 engine validation | Passed locally with `jsonschema==4.25.1`: `Draft202012Validator.check_schema` accepted both schemas, and the committed payload and manifest validated with URI format checking. Eight malformed source-URL variants were rejected by each schema. This is also covered by an engine-backed regression test and the independent `catalog-evidence-export` job added to the existing `preview-check.yml` workflow. GitHub's current pull-request checks use the base-branch workflow definition, so this new job will become executable once the workflow change is merged to the default branch; no hosted pass is claimed for this job yet. |
| `git diff --check` | No whitespace errors. |
| `python -m unittest tests.test_evidence_set tests.test_evidence_catalog -v` | 12 tests passed; 3 dependency-gated tests skipped because Lean and `z3-solver` are not installed in this environment. |
| `python -m compileall -q scripts/catalog_evidence_export.py tests/test_catalog_evidence_export.py` | Passed. |
| Hosted GitHub Actions | Unresolved: the maintainer and the latest PR check run report failures/cancellation. Job logs were not retrievable in this environment, so root causes are not asserted. The local checks recorded above passed; no hosted CI pass is claimed. |

The golden payload remains **2,195 bytes** with SHA-256 `8a25fd146c0fef1731b8a3864824e9bbf913f1dd4c5a8fb0a941a7540c8b5864`; the committed `expected/manifest.json` records the same digest and byte count. The focused and related regression suites were run after the follow-up code and test changes. The related suite ran 15 tests: 12 passed and 3 dependency-gated tests were skipped because Lean and `z3-solver` are not installed. The contribution commit carries the DCO sign-off trailer; no full repository test-suite pass is claimed.

## Source pin checks

The three fixture source digests were computed from the corresponding checked-out source files at the pinned base revision:

| Source | Revision-pinned link | SHA-256 |
| --- | --- | --- |
| `CONTRIBUTING.md` | [lines 34–42](https://github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/CONTRIBUTING.md#L34-L42) | `2b534f648c4ffd9ec974442efa36ab7348bc30c0e86604450d37b9dd319a8cf7` |
| `evidence/README.md` | [lines 6–11](https://github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/evidence/README.md#L6-L11) | `b48aa0298d279abb4f2cbc680188563a326e319c578d0dfa2407df67bff81080` |
| `evidence/evidence-v1.schema.json` | [lines 1–8](https://github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/evidence/evidence-v1.schema.json#L1-L8) | `21ae05d8f044697ef0dbb87856b5b2bb1111a3add09daa22af13d72ad27d63fe` |

The exporter does not download or independently authenticate those source files. A reviewer should reproduce the source-file hashes against the immutable URLs and record the result in `INDEPENDENT-REVIEW.md`.
