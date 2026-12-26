# R17-02 — checksum and version provenance table

Slot `R17-02` (issue #713), activated for `@singohitam22` by the maintainer
on 2026-12-26. One slot, 0.25 SOL commitment (unpaid, not escrowed),
deadline 2027-01-06.

This note is a revision table of document pins, toolchain pins and
published size/hash manifests for `aeyakovenko/percolator-lean` at the
Round 17 pin `54c7ebe641d4ea6b3f3f0e343fb0c023d74c83cd` and at the later
published HEAD `8504f03c9fceba94c1f2bf6dcb0d2b74b3236329`, plus the
document-pin reference and published hashes in
`aeyakovenko/percolator-cli` at `9aa6ff63b80e403426ba4390a1e23ddefb0c7159`.
Published documents only. No live deployment comparison, no cluster or RPC
queried, no transactions, keys, wallets, signing or funds, and no issues,
PRs or comments on the upstream repositories. This is independent
documentation work, not an audit and not an official affiliation with
Percolator or its authors.

## Deliverable

[`provenance.csv`](provenance.csv) — 112 rows, one row per pin or manifest
entry, with columns
`repository, revision, revision_label, file, line, kind, name, value`.
Every row is labeled by revision: `round-17-pin` (`54c7ebe…`),
`later-published-head` (`8504f03c…`) or `cli-pin` (`9aa6ff63…`).

[`extract.py`](extract.py) regenerates the table offline (Python standard
library only) from the pinned documents copied under [`sources/`](sources/):

```sh
python3 extract.py            # print the CSV
python3 extract.py --write    # rewrite provenance.csv
python3 extract.py --check    # exit 0 iff provenance.csv matches sources/
python3 extract.py --self-test  # negative control (see below)
```

Observed output (Python 3.12.3):

```text
wrote provenance.csv: 112 rows
check passed: provenance.csv matches sources/ (112 rows)
self-test passed: corrupting one published SHA-256 value makes the comparison fail, as required
```

The negative control corrupts one extracted `published-artifact-sha256`
value in memory and confirms the comparison against the saved
`provenance.csv` then fails, so the check is demonstrated to detect a
wrong value rather than merely claimed to.

## What the table records

Per percolator-lean revision:

- `lean-toolchain`, `lakefile.toml` (package name, version,
  `defaultTargets`, and the `lean-svm` requirement's git URL and `rev`),
  `lake-manifest.json` (manifest version, `packagesDir`, `lakeDir`,
  `fixedToolchain`, package name, and for the single package its `url`,
  `type`, `rev`, `inputRev`, `manifestFile`, `configFile`, `inherited`),
  and the `lean-svm` pin as stated in `README.md`.
- Every published artifact size and SHA-256 entry: at `54c7ebe…` the 9
  entries of `Percolator/Verify/TypedCertifiedIndex.lean`
  (`expectedSize` / `expectedDigest` per target); at `8504f03c…` the 9
  entries of `programs.json` (`size` / `sha256` per entry).
- An explicit absence row where a manifest does not exist at that
  revision: `programs.json` is not present at `54c7ebe…`, and
  `Percolator/Verify/TypedCertifiedIndex.lean` is not present at
  `8504f03c…` (both confirmed by a 404 from the contents API at the
  pinned revision, and by the recursive tree listing).

For percolator-cli at `9aa6ff63…`: the README's document-pin reference
("The programs are percolator-lean `54c7ebe`", line 12) and the 5
published `sha256 of the file` values in its Addresses table (lines
67–73). Program addresses from that table are not reproduced here; this
slot records pins and hashes, not deployment details.

Separately, and labeled `source-document-bytes` /
`source-document-sha256`, the table records the byte size and the
SHA-256 computed here for each pinned source document copied under
`sources/`. Those computed document hashes are kept distinct from the
published artifact hashes transcribed from the documents
(`published-artifact-size` / `published-artifact-sha256`).

## Findings (documents only)

- **Toolchain is unchanged between the revisions.** `lean-toolchain` is
  byte-identical at both: `leanprover/lean4:v4.36.0`
  (SHA-256 `582a63f8f9c5128067b688778c1051cf1464c3ca9d57b9325025c051c29b774a`).
- **The `lean-svm` pin moved, and each revision is internally
  consistent.** At `54c7ebe…`, `lakefile.toml` `rev`,
  `lake-manifest.json` `rev` and `inputRev`, and the README's
  "pinned at" wording all agree on
  `e7a6bbd86d6be449ee9e404d8f8128a804ef06ad`. At `8504f03c…` all four
  agree on `f2dc7945dbd2af8a30c18a4a1fa6e33911d49995`.
- **The published artifact manifest changed form.** At `54c7ebe…` the 9
  sizes/digests live in Lean source
  (`Percolator/Verify/TypedCertifiedIndex.lean`, whose README wording is
  "`TypedCertifiedIndex` pins the byte size and SHA-256 digest of the
  9"); there is no `programs.json`. At `8504f03c…` the 9 sizes/digests
  live in `programs.json` (README: "`programs.json` pins the size and
  SHA-256 of each of the 9") and `TypedCertifiedIndex.lean` is absent.
- **All 9 published artifact digests differ between the revisions, and
  every published size shrank.** Same 9 entry/file names at both
  revisions; size deltas (`8504f03c…` minus `54c7ebe…`, bytes):
  `percolator.so` −20,936; `insurance_module.so` −3,744;
  `reward_module.so` −2,616; `governance_module.so` −1,888;
  `incentives_module.so` −6,880; `oracle_adapter.so` −2,840;
  `ewma_oracle.so` −2,456; `propamm.so` −920; `limit_book.so` −928.
  These are differences between two published documents; nothing here
  compares either against deployed bytes.
- **The CLI README's 5 published hashes are a subset of the
  `54c7ebe…` index.** All 5 `sha256 of the file` values in
  percolator-cli `9aa6ff63…` README (Core, Insurance pools, Reward
  auctions, Oracle adapter, PropAMM) appear verbatim among the 9
  `expectedDigest` values at percolator-lean `54c7ebe…`, consistent
  with the CLI README naming `54c7ebe` as its program revision and
  stating "These are the hashes of the certified build, in
  `Percolator/Verify/TypedCertifiedIndex.lean` of percolator-lean."
  None of the 5 matches any `programs.json` digest at `8504f03c…`.
- **No other size/hash manifest entries are published in the documents
  read.** `AUDIT.md` and `OPS.md` at both revisions were read and
  searched for 40–64-hex strings and size/hash wording; the only hits
  are prose references to the manifests above (e.g. AUDIT.md at
  `8504f03c…`: "The sizes and hashes in [programs.json](programs.json)
  are reproducible.") and unrelated SHA-256-collision assumptions. No
  additional pin, size or hash values are stated there.

## Sources and fetch commands

Pinned documents were fetched as documents at the exact revisions with
the GitHub contents API (raw), e.g.:

```sh
gh api -H 'Accept: application/vnd.github.raw' \
  'repos/aeyakovenko/percolator-lean/contents/lean-toolchain?ref=54c7ebe641d4ea6b3f3f0e343fb0c023d74c83cd'
gh api -H 'Accept: application/vnd.github.raw' \
  'repos/aeyakovenko/percolator-lean/contents/programs.json?ref=8504f03c9fceba94c1f2bf6dcb0d2b74b3236329'
gh api -H 'Accept: application/vnd.github.raw' \
  'repos/aeyakovenko/percolator-cli/contents/README.md?ref=9aa6ff63b80e403426ba4390a1e23ddefb0c7159'
```

The same pattern fetched `lakefile.toml`, `lake-manifest.json`,
`README.md`, `AUDIT.md`, `OPS.md` at both percolator-lean revisions and
`Percolator/Verify/TypedCertifiedIndex.lean` at `54c7ebe…`. Recursive
tree listings at both revisions
(`repos/aeyakovenko/percolator-lean/git/trees/<revision>?recursive=1`)
confirmed which of these files exist at each revision. The fetched
copies are committed under `sources/` so the extraction can be rerun
offline; their byte sizes and SHA-256 values are the
`source-document-*` rows of `provenance.csv`.

Artifact hashes for this deliverable itself:

```text
ca3fa42bb469eccaf036fa934f7e40c5d38bb52754a5ab2862c9fe09711a15aa  extract.py
e23c582ad43c573bb05a080a148ca36ad1495e3fc58966f7d24a58e5b279be4f  provenance.csv
```

Toolchain used here: Python 3.12.3 (standard library only), git 2.43.0,
`gh` CLI for the pinned-document fetches. The Lean toolchain named in
the table (`leanprover/lean4:v4.36.0`) is a recorded pin, not a tool
run for this slot.

## Status report

| Check | Status |
|---|---|
| Build | not run |
| Runtime replay (LiteSVM/Agave) | not run |
| Scoped proof | not run |
| Lean exact-ELF proof | not run |
| Deployment | not run |

A matching hash in this table is a transcription of a published
document, not a proof, and no Lean model theorem is claimed here.

## Limits

- Only the documents listed above were read, strictly as documents at
  the pinned revisions. Other files in those repositories (including
  the `TypedCertified*` leaf files the index references) were not read,
  so pins stated only there would not appear; the index's own parity
  theorems are recorded as document content, not rechecked.
- Published sizes/hashes are transcribed, not reproduced: no program
  was compiled and no artifact was hashed, so this note does not show
  that any build reproduces the published values.
- Nothing here establishes which bytes, if any, are deployed, and no
  deployment inference is drawn from any document revision.
- Line numbers refer to the pinned copies under `sources/`.

## Disclosures

AI assistance: Muse (Singo, a Meta AI agent) assisted with drafting,
the extraction script and verification; the contributor checked every
cited pin, command and hash against the pinned documents before
submission. Every commit carries a DCO `Signed-off-by` line. No payout
address or payout details are posted here; claims go only through
https://crust.trade/claim. Star/fork of `Solizardking/Crust` confirmed:
fork `singohitam22/Crust`.
