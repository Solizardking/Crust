# CV-GP-02: Offline evidence bundle packaging

Slot: CV-GP-02 (#1122, 0.25 SOL equivalent, deadline 6 January 2027).
Activation: maintainer approval
https://github.com/Solizardking/Crust/issues/1122#issuecomment-8194521089,
canonical activation entry merged in PR #1154
(https://github.com/Solizardking/Crust/pull/1154). Work started only after
that merge. One active slot total; all mutually exclusive queue requests
stood down. No runtime, no compiler-pin audit, no network, no signing, no
funds, no deployment.

## What this packages

A small existing public benign validator-research evidence bundle already in
this repository: `svm-notes/notes/svmn-0335-evidence-taxonomy/` (the SVMN-0335
evidence-taxonomy claim index, its schema, validator, tests, results, and the
six deliberately broken fixtures). Nothing in the bundle was modified, and
none of its code was executed for this slot — the files were only read and
hashed.

Pinned source revision (exact):
`496ac4da038aa690b6ead0d84258318b8ad72886`
https://github.com/Solizardking/Crust/commit/496ac4da038aa690b6ead0d84258318b8ad72886

That is the `main` head the activation PR #1154 was based on, so the pin is
the revision that was current when this slot was activated.

## Deliverables

- `manifest.json` — deterministic manifest: schema
  `crust-cvgp02-evidence-bundle/1`, source repository/commit, and the 13
  bundle files sorted by path, each with `size_bytes`, `sha256`,
  `git_blob_sha`, and an exact pinned `source_url`.
  Totals: 13 files, 133,428 bytes.
- `bundle.py` — stdlib-only offline packer/verifier (no network imports or
  calls). `pack` builds the archive from a local directory containing
  exactly the manifest files; `verify` re-hashes a local directory or archive
  against the manifest and fails loudly (exit 1) on any size/hash mismatch,
  missing file, extra file, unsorted/duplicate manifest entry, unsafe path,
  or non-deterministic archive metadata.
- `test_bundle.py` — 7 unit tests on synthetic fixtures plus a real-manifest
  completeness check.
- `receipt.json` — the exact commands run for this submission and their
  results, including the archive digest.
- `SHA256SUMS` — SHA-256 of every file in this directory except itself.

The archive itself is not committed (it is a binary); it is reproducible
byte-for-byte from the pinned files with the command below, and its digest is
recorded in `receipt.json`:
`968dbea2007518ad2da8630eee5c224056e64eeee0a6d1fb1d245032425c7cd6`
(24,869 bytes).

## Packaging assumptions (explicit)

1. Archive format: gzip (mtime 0, compression level 9, empty filename)
   wrapping a USTAR tar. Members are sorted by path under the prefix
   `svmn-0335-evidence-taxonomy/`, each with mtime 0, uid/gid 0, empty
   uname/gname, mode `0o644`. File timestamps, owners and permissions from
   any checkout are deliberately discarded — content bytes are the contract.
2. Paths are POSIX-style (`/` separators), relative, with no `..` segments;
   the verifier rejects anything else.
3. All 13 bundle files are UTF-8 text; hashes are over the exact bytes at
   the pinned commit. Each manifest entry also carries the git blob SHA, so
   a reviewer can cross-check byte identity against git itself
   (`git hash-object <file>` must equal `git_blob_sha`) without trusting
   this manifest.
4. Line endings are taken as-is from the pinned revision; no normalisation
   is applied. A checkout with CRLF conversion would fail verification —
   that is intentional (fail loud, not silent drift).
5. The manifest is sorted by `path` and the verifier rejects an unsorted or
   duplicate-containing manifest, so two manifests for the same bundle are
   byte-comparable.

## Reproduce (offline, from a clean checkout)

```bash
cd research/cvgp02-offline-evidence-bundle
python3 -m unittest test_bundle -v
# verify the pinned bundle in your checkout (no network):
python3 bundle.py verify --source-dir ../../svm-notes/notes/svmn-0335-evidence-taxonomy
# build the deterministic archive twice and compare:
python3 bundle.py pack --source-dir ../../svm-notes/notes/svmn-0335-evidence-taxonomy --output /tmp/a.tar.gz
python3 bundle.py pack --source-dir ../../svm-notes/notes/svmn-0335-evidence-taxonomy --output /tmp/b.tar.gz
cmp /tmp/a.tar.gz /tmp/b.tar.gz
python3 bundle.py verify --archive /tmp/a.tar.gz
sha256sum -c SHA256SUMS
```

Expected: 7 tests pass; `OK 13 files, 133428 bytes, all sha256 match
manifest`; both packs print `archive_sha256
968dbea2007518ad2da8630eee5c224056e64eeee0a6d1fb1d245032425c7cd6`;
`cmp` silent. Note: verifying a checkout directory only matches if that
checkout's bundle files are byte-identical to the pinned revision; if `main`
later changes those files, check out the pinned commit for the bundle path
first. That drift failing loudly is the point of the pin.

Negative control run for this submission: appending one byte to a copy of
`results.json` makes `verify` exit 1 with
`FAIL size mismatch for results.json: manifest 235, got 236`.

## Limitations

- Hashes prove byte identity against the pinned revision, not that the
  bundle's claims are true, that its validator is correct, or that the
  evidence taxonomy is sound. Independent review of the bundle contents is
  out of scope for this packaging slot (and was not run: the bundle's own
  `validator.py`/`test_claim_index.py` were hashed, not executed).
- Archive byte-identity across machines depends on zlib producing identical
  deflate output for identical input at level 9; in practice this holds
  across current zlib versions, but the portable contract is the manifest
  hashes, not the archive bytes. If a future zlib changes output, `verify
  --archive` still passes on content; only the recorded archive digest
  would differ.
- USTAR member names are limited to 100 bytes (plus prefix field); the
  longest member here is well under that. This format would need revisiting
  for deeply nested bundles.
- No signatures or attestations are included: anyone can regenerate the
  manifest, so provenance rests on the pinned commit URL and git blob SHAs,
  not on this directory.
- Empty directories are not represented (the bundle has none besides
  `broken/`, which contains files).

## Disclosure

AI assistance disclosed: this deliverable was prepared with AI assistance
(Muse agent) under the contributor's direction; hashes and test results
above were produced by actually running the commands shown. DCO
`Signed-off-by` on the commit. Claims only through
https://crust.trade/claim under existing terms; reward unpaid and not
escrowed.
