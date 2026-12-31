# PO-GP-03: catalog snapshot provenance manifest

An offline, reproducible provenance manifest for the M8 market metadata receipts
in `research/percolator-oracle/m8`. It reconciles what those receipts declare
against what the repository actually holds, labels the scope of every claim, and
records each page that is missing rather than counting it as zero.

This is reconciliation and bookkeeping. It does not query a venue, an RPC
endpoint or an issuer page, it authenticates no source, and it says nothing
about prices, eligibility, liquidity or execution.

Bounty: issue #1128 (PO-GP-03, Wave A, master #1120). Milestone under review: M8.

## What it reconciles

The M8 receipts declare market counts, a raw response digest and two capture
digests. The repository holds the derived index but not the byte streams behind
those digests. The manifest separates the two:

- **Counts** are recomputed from the index bytes and compared with every number
  the receipts declare.
- **Invariants** check the receipts against each other, including the six symbol
  and mint pairs that appear in both the issuer seed and the mint observation.
- **Digests** are recorded with every place each one is declared. A digest whose
  byte stream is absent stays `recorded_only`. It is never reported as verified.
- **Scope labels** inventory every boolean in the five JSON receipts and single
  out the money facing ones, all of which must be false.
- **Missing pages** list the four absent byte streams and the two sources the
  receipts record as unretrieved.
- **Coverage** rebuilds the whole expected manifest from the pinned inputs and
  compares every record: inputs, counts, invariants, digest values and their
  declaration paths, missing page rows, scope flags, subject and limitations. A
  dropped, added, changed or duplicated record fails the run: the comparison
  counts occurrences rather than testing membership, so a record that appears
  twice is not the same manifest as one that appears once.
- **DCO** checks that the commit author identity appears as its own
  Signed-off-by trailer when `--dco-commit` is given. It reads the author and the
  trailer only. The committer field is outside what this helper checks and was
  inspected separately by the reviewer for the current commit.

## Pins

The M8 files are not on `main`. They sit on the percolator oracle research
stack. This manifest was measured at:

| field | value |
| --- | --- |
| commit | `0df2e45e6a240a2781a5a1098e4440009c731646` |
| ref | `research/percolator-oracle-m11-candidate-dec29` |
| directory | `research/percolator-oracle/m8` |

Every input is pinned by path, byte count, SHA-256 and git blob SHA-1 in
`manifest.json`. The blob check is verified against the checkout when
`check_manifest.py --git-repo` is given, so the pin is proven, not asserted.

## Reproduce

From a Crust checkout that contains the pin commit:

```sh
PIN=0df2e45e6a240a2781a5a1098e4440009c731646
mkdir -p /tmp/po-gp-03-pin
git archive "$PIN" research/percolator-oracle/m8 | tar -x -C /tmp/po-gp-03-pin

cd research/po-gp-03-catalog-provenance
python3 build_manifest.py --root /tmp/po-gp-03-pin --out manifest.json
python3 check_manifest.py --root /tmp/po-gp-03-pin \
  --git-repo "$(git rev-parse --show-toplevel)" \
  --dco-commit "$(git rev-parse HEAD)" \
  --manifest manifest.json --write-results results.json --write-markdown RESULTS.md
python3 -m unittest test_manifest
```

`build_manifest.py` refuses to overwrite an existing manifest when the pinned
inputs changed, so a drifted M8 file cannot silently rewrite the record.
`check_manifest.py` exits 1 on any failed check, and with `--strict` also when
anything stays unverified. Rebuild the manifest, diff it against the committed
one, and a dropped or altered record shows up as a failed `coverage.*` check.

To verify a recorded digest, supply its byte stream:

```sh
python3 check_manifest.py --root /tmp/po-gp-03-pin \
  --capture-dir /path/to/captures --manifest manifest.json
```

A file named `<digest-id>.bin` in that directory is hashed and compared. Today
none of the four byte streams is available, so all four stay unverified.

## Files

| file | role |
| --- | --- |
| `manifest.json` | generated record: pins, counts, invariants, digests, scope labels, missing pages |
| `RESULTS.md` | generated evidence table from the last run |
| `results.json` | machine readable form of the same run |
| `provenance_core.py` | measurement code shared by the builder and the checker |
| `build_manifest.py` | builds `manifest.json` from the pinned receipts |
| `check_manifest.py` | recomputes every check and reports pass, fail or unverified |
| `test_manifest.py` | 35 tests over synthetic fixtures: tamper, omission, mutation, duplication and path independence |
| `VERIFICATION.md` | defects found and fixed while building this, and what was not run |

## Results at a glance

Last run over the pinned receipts: 133 checks, 126 pass, 0 fail, 4 unverified,
3 claim only. The run is byte identical from any checkout path: absolute paths are
normalised to `<root>`, `<git-repo>` and `<capture-dir>` in `results.json`. The four unverified checks are the four recorded digests, which
cannot be recomputed because the byte streams are absent. The three claim only
counts restate numbers that need those byte streams.

Counts reconciled: 193 rows, 193 distinct symbols, 104 PERP, 89 SPOT, 170
unclassified, 20 STOCK, 3 INDEX, 190 visible, 3 hidden, 6 issuer mints, 7 mint
metadata matches. All twelve invariants hold. `RESULTS.md` is the table; it is
generated from `manifest.json` and the run, never typed.

## Scope labels

Forty nine booleans appear across the five JSON receipts. Twenty eight of them
are money facing, covering price qualification, market activation, oracle
authentication, Percolator compatibility, Raydium pool verification, Sunrise
listing verification, independent raw replay, catalog completeness and market
qualification. Every one is false. The manifest fails if any of them is ever
raised.

One disagreement is recorded rather than resolved: the issuer seed marks every
mint as not RPC corroborated, while the later mint observation reports the same
six mints observed over RPC. Both records are kept. The observation is owner
reported and not independently replayed, so it raises the evidence level without
settling it.

## Missing pages

| record | why |
| --- | --- |
| `backpack_raw_response` | the receipt declares the response digest, the bytes are not in the repository |
| `capture_usdc_finalized` | owner capture digest declared in two files, bytes absent |
| `capture_issuer_mints` | owner capture digest declared in two files, bytes absent |
| `rpc_baseline_earlier_cli` | earlier CLI capture digest declared once, bytes absent, slot null |
| `raydium_catalog` | the receipt records HTTP 403 for the public pool listing, so coverage is not established |
| `sunrise_catalog` | the receipt records that provider documentation was not retrievable, so coverage is not established |

Issue #1159 counts three missing M8 artifacts. The receipts themselves record
four distinct digests without bytes. The fourth is the earlier CLI capture, which
carries no slot number. This manifest records all four.

## Independent review

The author of this package is not its independent reviewer. A review that
settles the question would rebuild the manifest from the pin, compare
`manifest.json` and `results.json` against the rebuild, run the tests, and check
the two cross file claims that matter most: that the index digest is not the raw
response digest, and that the six symbol and mint pairs agree between the seed
and the observation. Supplying any one of the four absent byte streams would
turn a recorded digest into a verified one.

Limitations are listed in `manifest.json` under `limitations` and in
`VERIFICATION.md`.

## License and disclosure

Apache-2.0, matching the repository. AI assisted implementation and local
testing, with maintainer review required. Commits carry DCO sign-off.
