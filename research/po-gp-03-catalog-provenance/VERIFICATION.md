# Verification record

What was run, what it found, and what it does not cover.

## Runs

| run | command | result |
| --- | --- | --- |
| unit tests | `python3 -m unittest test_manifest` | 35 tests, all pass |
| build | `python3 build_manifest.py --root /tmp/po-gp-03-pin` | exit 0, 8 inputs, 15 counts, 12 invariants, 4 digests, 6 missing pages |
| check | `python3 check_manifest.py --root /tmp/po-gp-03-pin --git-repo <checkout> --dco-commit <head> --write-results --write-markdown` | exit 0, 133 checks, 126 pass, 0 fail, 4 unverified, 3 claim only |
| path independence | same check from two copies of the pinned tree | `results.json` byte identical |

Unverified is not a pass. The four unverified checks are the four recorded
digests whose byte streams are not in the repository.

## Defects found and fixed before this commit

1. The decimals invariant read a `decimals` field while the observation entries
   carry `rpc_reported_decimals`. Against the real receipt it reported 0 of 6 and
   the build exited 1. Synthetic fixtures used the other name, so only the real
   run exposed it. Fixed to read the documented field, to name the field it read
   in the invariant detail, and to return an explicit failure when no decimals
   field exists instead of a silent zero.
2. The checker called the invariant registry entry directly. The registry holds
   `(id, statement, function)` triples, so every run raised
   `TypeError: 'tuple' object is not callable`. Fixed by unpacking the function.
3. The scope comparison passed Python sets into the results document. Sets are
   not JSON serializable, so `results.json` was created and left empty while the
   run appeared to have happened. Fixed by comparing sorted lists.
4. After a tampered input was rebuilt into a manifest, the manifest recorded the
   tampered numbers as its own recomputed values and the checker's recomputed
   comparison passed. The mismatch only showed in the build exit code. Added
   `count.consistency.*`, which checks declared against recomputed inside the
   manifest, so a rebuilt manifest that carries a mismatch still fails.
5. Per capture mint counts were reported as claim only with no reason given.
   Notes added, so a reader sees that the capture bytes are what is missing.
6. One tamper test replaced a string that does not occur in the file it edited.
   The test passed without tampering anything. Replaced with an appended byte so
   the test actually mutates the input.
7. The prose reconciliation originally assumed digits. The review note writes
   `three INDEX` and `three hidden`, so a digits only parser would have failed on
   the real file. The parser accepts digits and number words, and raises instead
   of returning an empty result when the sentence shape changes, so a reworded
   review cannot pass silently.

## Revision after maintainer review, 2026-12-30 00:33Z

The maintainer ran an independent data review at the first head and asked for one
focused revision before scoped acceptance. Three changes follow from that request.

8. Coverage was partial. The checker compared the records the manifest carried
   against the receipts, but a manifest that simply omitted a count, an invariant,
   a digest, a missing page row or a scope flag still passed. The checker now
   rebuilds the whole expected manifest from the pinned inputs and compares every
   section record by record, so an omission and a mutation both fail. Ten
   regression tests cover omission and mutation across every section.
9. `results.json` carried the absolute checkout path in check details, so a clean
   replay from another directory produced different bytes. Absolute paths are now
   normalised to `<root>`, `<git-repo>` and `<capture-dir>`, and a test runs the
   same check from two directories and compares the results byte for byte.
10. The DCO trailer did not correspond to the commit author: the author email was
    `samudis514@gmail.com` while the trailer used the GitHub noreply address. The
    commit was amended so author, committer and trailer share one identity, and
    `check_manifest.py --dco-commit` now fails when they diverge. The check output
    deliberately omits the commit id so the results file stays stable across an
    amend.

AI disclosure is unchanged and stays in the README, the pull request body and this
record.

## Second review, 2026-12-30 01:21Z

11. The coverage comparison tested membership, not occurrence counts, so a
    manifest carrying the same record twice still passed. Every section now
    compares `Counter` results: a record present twice is reported as one
    omitted and one added, and the detail line names the duplicated record. Three
    duplicate tests were added, for counts, scope flags and missing pages.

The DCO helper reads the commit author and the Signed-off-by trailer. It does not
read the committer field, and this record says so rather than implying a wider
check. The reviewer inspected committer correspondence for commit 76ca64a
separately.

## Cross file claims that carry the most weight

- The derived index digest `d93b7e342b7d37075134f455ea7ad84df53aa65d82fe0e48819e57fa74300d32`
  is not the raw response digest `b88dc1410570c335020bead1effe08535c3991d764e3be3107775acddf8e898e`.
  The invariant `index_not_raw` fails if they ever become the same value, which
  would mean someone had substituted one artifact for the other.
- The six symbol and mint pairs agree between `issuer-identity-seed.json` and
  `owner-mac-issuer-mint-observation.json`. Agreement between two files written by
  the same contributor is not independent RPC replay, and the manifest says so.
- The USDC and issuer mints digests each appear identically in two files. That is
  a consistency check on the record, not a check on the bytes.

## Not run, and not claimed

- No network request of any kind. No venue API, no RPC endpoint, no issuer page.
- No re-derivation of any digest from raw bytes, because none of the four byte
  streams is in the repository.
- No independent replay of the owner reported RPC summaries.
- No Raydium or Sunrise snapshot, so neither coverage is established. The receipts
  record HTTP 403 and an unavailable documentation site.
- No price qualification, market activation, signing, deployment or execution.
- No claim that the M8 counts describe the venues today. They describe the pinned
  snapshot from 2026-12-29.
- The builder and the checker share `provenance_core.py`. A defect in that module
  would agree with itself. The checker mitigates this by re-parsing every declared
  number from the receipts, so a wrong manifest number and a wrong receipt number
  fail separately, but the shared module remains a known limit of this package.

## For the independent reviewer

Rebuild from the pin, compare the rebuilt `manifest.json` against the committed
one, run the tests, and try to make the checker pass a wrong number. The tamper
tests in `test_manifest.py` are the shape of that attempt. Supplying one of the
four absent byte streams through `--capture-dir` is the fastest way to raise the
evidence level above `recorded_only`.
