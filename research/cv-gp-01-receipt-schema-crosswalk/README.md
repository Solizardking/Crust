# CV-GP-01 — Receipt schema compatibility crosswalk

Offline, documentation-only crosswalk of the two published validator-gate
receipt schemas named in #1121. No execution, no instruction-coverage audit,
no runtime/consensus/voting claim.

## Pinned sources (exact revisions)

| Receipt | Schema id | Source | Pinned commit | PR |
|---|---|---|---|---|
| CV-15 frozen baseline | `crust/cv15/frozen-baseline/v1` | `research/cv15/frozen-baseline.json` | `f5a06ba4368aa49a00d510089b070dbb221f71d5` | #1095 |
| CV-16 receipt | `crust/cv16/receipt/v1` | `research/cv16/receipt.json` | `27bd773fd7e5c0a59acfe9a7e8160765686114cd` | #1100 |

Byte-identical copies of both pinned files ship in this directory
(`cv15-frozen-baseline.json`, `cv16-receipt.json`) so the checker runs fully
offline; their SHA-256 digests are recorded in `field-dictionary.json` and
`MANIFEST.sha256`. Both source PRs were still open at pin time, so these are
pinned published drafts, not merged-main artefacts — if either PR rebases,
re-pin before citing.

## Headline result

The two schemas share exactly **one** field path: top-level `schema`
(string in both). CV-15 has 38 field paths, CV-16 has 92; 37 are CV-15-only
and 91 are CV-16-only.

Counting rule (so the numbers can be challenged fairly): a "field path" is
every dotted path in the pinned instance, containers included, array
elements written `[]`. That means dynamic instance keys count as paths —
44 of CV-16's 92 sit under `inventory.families.*` (11 family names ×
container + 3 counters), and 2 are repo-relative path keys under
`reference_executables_sha256` whose slashes make dotted notation ambiguous.
A future receipt with a new instruction family would therefore read as
"unknown field" to a strict checker: family names are data, not schema,
and the dictionary records them as observed instance keys, not as a closed
schema enumeration. A consumer written against one receipt therefore
cannot read the other by name matching — every other concept moved, split,
was renamed, or exists on only one side. The machine-readable partition and
per-field types/examples are in `field-dictionary.json`
(`crosswalk.shared_paths`, `cv15_only_paths`, `cv16_only_paths`).

## Semantic correspondences (selected; name-only diff would miss these)

This table is selective, not exhaustive — the full partition is the
machine-readable lists in `field-dictionary.json`. Other dropped/added
items include CV-15's `stack_base` and remaining `scope.*` flags and
CV-16's top-level `platform`.

| CV-15 | CV-16 | Relation |
|---|---|---|
| `rust_toolchain` | `rust` | renamed; both pin Rust 1.99.1 |
| `reference` (one string) | `inventory.reference`, `verifier.reference`, `ordinary.reference` | split; values differ per section (solana-sbpf 0.27.0 vs Agave 4.5.2), merging loses which reference each count used |
| `scope.full_runtime_execution` | `inventory.full_runtime_execution`, `ordinary.full_runtime_execution` | moved + duplicated; false everywhere |
| `scope.voting` | `inventory.voting`, `ordinary.voting` | moved + duplicated; false everywhere |
| `review` (paragraph) | `evidence` (short string) | renamed + narrowed; both say not independently reviewed |
| `fixtures.*.commit` | — | dropped; CV-16 pins no source commit for itself |
| — | `reference_executables_sha256` | added; hashes executables by repo-relative path keys |
| `status` | — | dropped; CV-16 has no top-level status |

Nested schema ids also differ in kind: CV-16 sections carry their own
`schema` fields (`crust/cv16/instruction-inventory/v2`,
`crust/cv16/verifier-reference/v1`, `crust/cv16/ordinary-reference/v1`),
while CV-15 nests fixtures without per-section schema ids. Note the
inventory is already at v2 while its containing receipt is v1 — version
numbers are per-section, not global.

## Compatibility reading

- **Additive within a section is safe** only if consumers ignore unknown
  fields; neither receipt states an unknown-field policy, so that is an
  assumption, not a guarantee.
- **Renames are breaking** (`rust_toolchain`→`rust`, `review`→`evidence`):
  a strict reader of one version fails on the other, which the negative
  control `test_cv15_receipt_against_cv16_dictionary_rejected` demonstrates.
- **Duplicated negative flags** (`voting`, `full_runtime_execution` in two
  CV-16 sections) can disagree with each other in a future receipt; nothing
  in either schema forces them equal. The checker asserts both are false in
  the pinned instances but cannot enforce cross-section agreement in general.
- **Counts are not cross-comparable**: CV-15 counts are per-platform fixture
  totals (e.g. 16,776 represented-account comparisons per platform), CV-16
  counts are inventory/verifier/ordinary totals. Same-named concepts
  (`reference`, hash fields) do not imply same denominators.

## Reproduce (offline, <1 minute)

```sh
cd research/cv-gp-01-receipt-schema-crosswalk
python3 check_crosswalk.py        # PASS line + field counts + digests
python3 -m unittest test_check_crosswalk -v   # 6 tests incl. negative controls
sha256sum -c MANIFEST.sha256
```

## Limitations

- One pinned instance per schema: The dictionary marks fields `observed_in_pinned_instance`,
  not proven required by a schema
  definition — neither receipt ships a formal JSON Schema, so optionality
  cannot be established from the artefacts.
- Field semantics are taken from names, values, and the pinned
  `research/cv15/STATE-SCOPE.md` / `research/cv16/EVIDENCE.md` prose; where
  prose and receipt could diverge, the receipt bytes win and the gap is
  noted, not resolved.
- This crosswalk says nothing about whether the underlying qualification
  claims are correct (that is CV-EVID-01/02/03 territory), and nothing
  about instruction coverage.
- Both receipts keep `voting: false` and `full_runtime_execution: false`;
  nothing here upgrades those claims.

## AI disclosure

Prepared with AI assistance (Muse); digests, field counts, and the crosswalk partition are
recomputed by the shipped checker (pin commit/PR metadata is checked for
agreement with the checker, not proven against upstream offline) and were
reviewed before submission. DCO sign-off on the commit.
