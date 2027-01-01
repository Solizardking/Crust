# VERIFICATION: CV-EVID-02 review package

Checks run on this package before it was pushed, in the order they were run. Defects found in the
package itself are numbered V1 onward and were fixed and re-checked before the commit that carries this
file.

## Environment

| | |
|---|---|
| Host | Linux x86_64 container, Python 3.10.12 |
| Repository state | detached at the CV-15 freeze `f5a06ba4368aa49a00d510089b070dbb221f71d5` |
| Network | not used by any check below; the clone and the `git fetch` of the pull-request heads are the only network operations in the session |

## Checks

| # | Check | Command | Result |
|---|---|---|---|
| 1 | Pin resolves and is the freeze commit | `git log -1 --format='%H %s' f5a06ba436` | `f5a06ba4368aa49a00d510089b070dbb221f71d5 Freeze bounded cross-platform CV-15 baseline evidence` |
| 2 | Every cited commit exists | `manifest.py` `commit_meta()` over the nine cited hashes | 9 of 9 exist; 0 of 9 are ancestors of `main` |
| 3 | Every reviewed file exists at the pin | `manifest.py` `unresolved_references` | empty |
| 4 | Counts reconcile | `python3 -B evidence/cv-evid-02/manifest.py` | C1–C7 all `match: true` |
| 5 | Manifest is deterministic | ran `manifest.py` twice, compared `sha256sum` | identical: `861d34fbc241ad8f56b16af15d0ceb633e3d45f81d7edd21366ae8a2b9395a96` |
| 6 | Report numbers come from results | `build_report.py` reads `results.json` only | no literal count appears in `build_report.py` |
| 7 | Clean-publication test passes here | `python3 -B -m unittest research.cv15.test_durable_checkpoint -v` | `Ran 1 test ... OK` (0.004s) |
| 8 | Both scripts reproduce from a `main` checkout | checked out `main`, re-ran `manifest.py` and `build_report.py`, diffed against the committed files | identical, no diff |
| 9 | Report renders | `python3 -B evidence/cv-evid-02/build_report.py > REPORT.md` | 1,941 words, tables populated, no empty cells |

## Defects found in this package and fixed

**V1. The fixture parser missed one fixture's hash line.** The first version matched only
`(\d+)/(\d+) bank hashes`. The transfer fixture states "17/17 bank hash comparisons" (singular), so it
parsed as `None`, the fixture was dropped from the sum, and the run died on
`TypeError: unsupported operand type(s) for +: 'int' and 'NoneType'`. Fixed by matching `bank hash`
without the trailing `es`; C3 and C4 then computed 11,235 and 34 and matched the stated values.

**V2. Consolidated block indexed a dict as a match object.** `int(cons.group(1))` raised `TypeError`
because `cons` holds three match objects under keys. Fixed to `cons["bank_hashes"].group(1)`.

**V3. The first `results.json` embedded local git ref names.** It recorded `reachable_from` as
`pr/1095`, `pr/1098` and so on, which are refs I created in this checkout. On the maintainer's machine
those names do not exist, so the file would not have reproduced. Replaced with a stable `on_main`
boolean plus the resolved `pull/<n>/head` SHAs, which are identical everywhere.

**V4. Report figures were going to be typed into the prose.** The first draft of the report repeated
counts by hand. Replaced with `build_report.py`, which emits the report from `results.json`, so the
prose cannot drift from the computed values. Check 5 and check 6 exist because of this.

**V5. Not a defect, recorded as an observation.** `bounded_checkpoint_recovery.py:18` writes
`"clean_process_restore_roundtrips": 6` as a literal rather than summing the two receipts. The literal is
guarded: lines 11–17 assert that each receipt reports exactly 3 roundtrips and 17 bank hashes, so a
change in either fixture fails the run instead of silently producing a wrong total. I left the upstream
code untouched, since this is a review.

## Not run, and why

The three bounded fixtures (`bounded_qualification`, `bounded_checkpoint_recovery`, and the two
`initial_snapshot_*` replays) were not executed. They require an Agave 4.5.2 diagnostic executable that
is supplied by path, and the pinned tree contains no build manifest, script or documented command that
produces it: `research/cv15/agave_bank_inputs.rs` is the diagnostic source, and nothing in the repository
references it. Rebuilding Agave 4.5.2 also needs a Rust toolchain and network access, both excluded by
this slot's scope. The two diagnostic digests the documents cite are therefore author-reported in this
review, and are labelled that way in the report.

## Scope flags kept

This package makes no runtime, network, consensus, voting, signing or deployment claim. `REPORT.md`
states the same limits, and the review adds no scope of its own.
