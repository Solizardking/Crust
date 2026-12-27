# Receipt — `receipt.json` field documentation

`replay.py --check --write-receipt` writes one machine-readable receipt,
`receipt.json`, next to `replay.py`. The receipt is the object a
reviewer checks; the README is prose *about* it. Field names follow the
repo's receipt conventions (compare `research/replay-template/RECEIPT.md`,
PR #857) so receipts stay comparable across packages. `receipt.template.json`
in this directory is the fill-in skeleton; it is not a result.

The prover half of the evidence has its own receipt: run
`python3 tools/negative_tests.py --case <example-slug> --report-file <path>`
and quote its report (schema `crust/negative-tests-report/v1`) in the
instantiated README, as PR #890 does. This receipt does not restate the
prover's verdicts — it records the reference replay and the variant
structure checks that `replay.py` itself performed.

## Top-level fields

| Field | Meaning |
|---|---|
| `template` | Must be explicitly `false` in an actual receipt; a template or placeholder receipt is refused by reviewers and by this harness's own marker scan. |
| `slot` | Slot id the example is evidence for (e.g. `"BUILD-07"`). |
| `example` | The example slug (its directory name under `examples/`). |
| `issue` | URL of the Crust issue for the slot. |
| `run_utc` | Run timestamp, ISO-8601 UTC. Non-reproducible metadata; the evidence is the pinned files and their hashes, not the clock. |
| `checks` | Map of check name → `{"pass": bool, ...detail}`. Every check the harness ran appears exactly once; an absent check is not a passed check. |
| `source_sha256` | Map of package-relative file path → SHA-256 observed at run time: the positive program, the four variants and their expected files, the reference, `cases.json`, and `expected_results.json`. |
| `verdict` | `"pass"` iff every entry in `checks` has `"pass": true`; otherwise `"fail"`. The harness exit code mirrors it (0 ⇔ pass, once instantiated). |

## Check records

| Check name | Detail fields | Passes when |
|---|---|---|
| `cases_byte_compare` | `cases` (count), `bytes` | the replayed named cases, canonically serialized, are byte-identical to the pinned `expected_results.json` (the whole document, sweep included) |
| `sweep_byte_compare` | `sequences`, `steps`, `accepted`, `refused` | a sweep is configured and its totals are part of the same byte-compared document; omitted entirely when no sweep is configured — never present-but-empty |
| `variant_broken_01` … `variant_broken_04` | `flaw`, `first_broken_contains` | the variant file exists, differs from the positive program, keeps every stated rule (`always` / `ensure` line) of the positive program verbatim, and its `broken/*.expected.json` pins `expect: "refused"`, a one-mechanism `flaw`, and a `first_broken_contains` whose rule is a stated rule of the positive program |

## Reading a receipt — reviewer checklist

1. `template` is explicitly `false`, no `BUILD-TEMPLATE-PLACEHOLDER`
   marker remains anywhere in the package, and `verdict` is `"pass"`.
2. `source_sha256` matches the files as committed — recompute the
   hashes; do not take the receipt's word for them.
3. All four `variant_*` checks are present. Three is not four: the
   pattern's coverage is the four canonical mechanisms (see README).
4. The prover receipt from `tools/negative_tests.py` is quoted in the
   README and agrees with the `first_broken_contains` values recorded
   here — the harness's structural check does not substitute for the
   prover actually refusing each variant.
5. Spot-check at least one case row in `expected_results.json` by hand
   against the reference's rules.
