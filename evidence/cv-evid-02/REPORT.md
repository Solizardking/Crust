# CV-EVID-02: checkpoint and recovery receipt review (CV-15)

Slot CV-EVID-02 of the Crust bounty program ([#1113](https://github.com/Solizardking/Crust/issues/1113)),
0.25 SOL equivalent, deadline 6 January 2027. Review by `Jarvis-184`, 29 December 2026.

**Scope of this document.** Review the CV-15 checkpoint receipts and the pinned recovery documentation,
separate clean restore from unexpected interruption that was not tested, verify counts and artifact
references, and record coverage gaps. Documentation only: I ran no runtime, no network, no crash
injection and no consensus workflow. This is an independent review, not a reproduction of the runtime
fixtures, which need a locally built Agave 4.5.2 diagnostic that the repository does not contain.

**Result.** The recovery numbers reconcile exactly across the three places that state them, and every
commit the documents cite exists. The checkpoint evidence establishes clean-process restore and
continuation on two platforms. It does not establish recovery from an unexpected interruption, and the
documents say so themselves; this review records precisely which interruption paths remain open and why.
I found no count error, no broken commit reference and no overstated recovery claim.

## 1. Pins reviewed

Everything below is read at the CV-15 frozen baseline `f5a06ba436`
("Freeze bounded cross-platform CV-15 baseline evidence"), committed 2026-12-28T23:45:29-05:00.

| Commit | Subject | Reachable from `main`? |
|---|---|---|
| `22aec470110b` | Exercise ordinary local replay state progression | no |
| `390a170a2c16` | Update qualification matrix with reproduced compiled-program | no |
| `485264b975da` | Compare bounded compiled inventory execution from one initia | no |
| `7016e2330f9a` | Check ordinary local checkpoint publication and replacement | no |
| `7836c392184e` | Compare bounded ordinary transfer state from single initial  | no |
| `8bc556428906` | CV-14 M4: replay consecutive blocks and compare with Agave's | no |
| `bca8e4ba3b0d` | Run both ordinary transaction fixtures with checkpoint conti | no |
| `f5a06ba436` | Freeze bounded cross-platform CV-15 baseline evidence | no |
| `fb7cbcb56e6d` | Record consolidated owner Mac bounded qualification receipt | no |

9 of the 9 cited commits are reachable only from the open pull-request branches
(`#1079`, `#1095`, `#1098`, `#1100`), not from `main`. A reader who starts from `main` finds no CV-15
material at all: `research/cv15/` and the freeze commit itself are branch-only. This is a reference
problem for anyone reproducing the work, not an error in the numbers, and it is the reason this review
pins the commit hash rather than a branch name.

## 2. Files reviewed

| File at pin | SHA-256 | Bytes |
|---|---|---|
| `research/cv15/STATE-SCOPE.md` | `3853b5d06f23796e846ebd0776486fd724f7a36ba4627c0d21be9fd25f6645d7` | 11,872 |
| `research/cv15/RUNTIME-COVERAGE.md` | `a6105559a3f801be1482f1c27fc514b423103b9d66caaddfe700e0ea08073876` | 3,036 |
| `research/cv15/QUALIFICATION.md` | `a4855c553bdc5969cd002bb33e16e0f6d1b199abadcbbccfabe9bc3452b46de2` | 2,213 |
| `research/cv15/frozen-baseline.json` | `f7254ee69aea0d8df7576667c729ef278e4c516f825f15e91d8495285f54c04d` | 1,858 |
| `research/cv15/durable_checkpoint.py` | `518ca5c487ee976399681ef77e65b3833bd628e81cbd83319991ba76a65b106e` | 1,006 |
| `research/cv15/checkpoint_roundtrip.py` | `08149e9ce3a952ce09a4cb05a5e6f10c7ceb1032030db2cdf3b3c1ff440ac17b` | 2,862 |
| `research/cv15/bounded_checkpoint_recovery.py` | `b588157fef5b92e7c3d5810c39d8c9433b64ad9973ae63220d4c295891a9d4d7` | 1,466 |
| `research/cv15/test_durable_checkpoint.py` | `a0a5be67691f497e6f893389bf903fc3d0a12dc54ba7d59a4dc79e13d1fe80c7` | 604 |
| `research/cv15/initial_snapshot_transfers.py` | `3ddc7a4ffa9ac5748e76d7255e59137d6af05664efb63194b755eea412edd0c0` | 7,118 |
| `research/cv15/initial_snapshot_program.py` | `f1cbf5434b12710be2ea50e8b59130fdc4986857f6fa95fab46f239c3a023a69` | 7,316 |
| `research/cv15/bounded_qualification.py` | `fa014fd5e0b6072dd7118f9657205234a7e6c57e85b6b2f9fd040b2caa2d4c17` | 2,621 |

## 3. Count reconciliation

`manifest.py` parses the numbers out of the prose in `STATE-SCOPE.md`, reads `frozen-baseline.json`,
and recomputes the totals arithmetically from the per-fixture figures. No number is entered by hand.

| # | Claim | Stated | Recomputed | Match |
|---|---|---|---|---|
| C1 | consolidated bank hashes equal the sum of the three fixtures | 51 | 51 | yes |
| C2 | consolidated represented account comparisons equal the sum of the three fixtures | 16776 | 16776 | yes |
| C3 | checkpoint-roundtrip account comparisons equal the two transaction-bearing fixtures only | 11235 | 11235 | yes |
| C4 | checkpoint-roundtrip bank-hash comparisons equal the two transaction-bearing fixtures only | 34 | 34 | yes |
| C5 | roundtrips per platform equal checkpoint slots times fixtures | 6 | 6 | yes |
| C6 | frozen-baseline checkpoint counts agree with STATE-SCOPE prose | accounts=11,235, hashes=34, roundtrips=6 | accounts=11,235, hashes=34, roundtrips=6 | yes |
| C7 | frozen-baseline qualification counts agree with STATE-SCOPE consolidated prose | accounts=16,776, bank_hashes=51, transactions=160 | bank_hash_matches=51, represented_account_comparisons=16,776, signed_local_transactions=160 | yes |

All 7 checks match. Concretely: the three fixtures report 17/17,
17/17 and 17/17
bank hashes, which sum to the stated consolidated 51; their account comparisons
(5,541 + 5,609 + 5,626) sum to the stated 16,776.
The checkpoint-continuation figures cover only the two transaction-bearing fixtures:
17 + 17 = 34 bank-hash comparisons and
5,609 + 5,626 = 11,235 account comparisons, and 3 checkpoint
slots (4, 8, 12) times two fixtures gives the stated 6 roundtrips per platform.
`frozen-baseline.json` repeats the same figures, and they agree.

The signed-transaction total is the one number I could not re-derive from a per-fixture figure:
`STATE-SCOPE.md` states 160 (80 transfers plus 80 compiled calls) but the per-fixture
sections state those two counts in words ("80 ordinary signed local fixture transfers", "80 ordinary
signed fictional inventory Crust program calls"), so the total depends on reading those two sentences.
It is consistent; it is simply not machine-derived, and I am noting that rather than calling it verified
by arithmetic.

## 4. What the checkpoint evidence establishes (clean restore)

The recovery claim is "clean-process checkpoint continuation", and the code supports exactly that:

- `research/cv15/checkpoint_roundtrip.py:47` spawns a **separate Python process**
  (`subprocess.run([sys.executable, "-B", "-m", "research.cv15.checkpoint_roundtrip", path])`), which
  loads the checkpoint from disk, verifies it and reserializes it to stdout.
- `checkpoint_roundtrip.py:22` (`verify_checkpoint`) checks three things on restore: the restored
  application digest equals the recorded `state_sha256`, the parent list length equals `slot + 1`, and
  the recomputed represented bank commitment equals the last recorded parent. A checkpoint that had been
  silently altered would fail the third check.
- `checkpoint_roundtrip.py:49` compares the reserialized checkpoint to the original object and raises
  "clean-process restored checkpoint differs" on any difference, so the roundtrip is byte-faithful at the
  JSON level, not merely "loads without error".
- `research/cv15/durable_checkpoint.py:8` publishes with the standard atomic-replacement pattern: write a
  temporary file in the destination directory, `flush`, `fsync` the file, `os.replace`, then `fsync` the
  directory. The temporary file is created in `path.parent`, so the rename stays on one filesystem.

That is a correct implementation of atomic publication, and the three checkpoint slots
(4, 8, 12) in both transaction-bearing fixtures are exercised through it.

## 5. What is not established (unexpected interruption)

The documents state `abrupt_crash_recovery: false` (`bounded_checkpoint_recovery.py:21`,
`frozen-baseline.json`), and the code review below shows which interruption paths are therefore open.
Each gap is a path a real crash can take; none of them is covered by a test in the pinned tree.

**G1. Process death between the temporary write and `os.replace`.** The cleanup at
`durable_checkpoint.py:18-20` runs only for a Python exception. A `SIGKILL` at that moment leaves an
orphan `.checkpoint-*` file in the directory. `test_durable_checkpoint.py:15` asserts the directory holds
exactly one entry, but only on the clean path; nothing asserts that an orphan is absent or removable after
a kill.

**G2. Process death between `os.replace` and the directory `fsync`.** `durable_checkpoint.py:22-27` makes
the rename durable only when the directory `fsync` completes. A crash inside that window can leave either
the old or the new name after remount, depending on the filesystem, and no test exercises the window.

**G3. Torn or corrupted checkpoint on load.** `durable_checkpoint.py:32` loads with a bare
`json.loads` and no schema or digest validation. A truncated or partially written file raises
`JSONDecodeError` from `load` itself, and a file that is valid JSON but wrong raises nothing until
`verify_checkpoint` runs. The digest check exists, but it lives in the roundtrip path, not in `load`, so
any other caller reads an unverified checkpoint.

**G4. No last-known-good fallback.** There is a single checkpoint path. There is no second slot, no
retained previous file and no recovery selection, so "recovery" here means "read the one file that
exists", not "choose the newest consistent one".

**G5. Concurrent writers.** `publish` takes no lock. Two writers to the same path interleave through
independent temporary files and the last `os.replace` wins silently. No test covers this.

**G6. Atomic publication is verified on Linux only.** `frozen-baseline.json` records
`atomic_publication.platforms_verified: ["linux-arm64"]` and
`macos: "pending"`. The clean-process continuation itself is recorded on both
platforms (`macos-arm64, linux-arm64`), but the atomic-publication step that
`durable_checkpoint.py` implements has a macOS replay still pending, and the `fsync`-on-directory call is
exactly the kind of operation whose behaviour differs between platforms.

**G7. Media durability is out of scope by construction.** No power-loss or disk-level test exists, and
none is claimed. `fsync` orders data to the device, not to stable media; that boundary is not crossed
anywhere in this work and should not be read into the receipts.

## 6. Effect on the stated claim

The claim in the pinned documents is narrow and correct: clean-process checkpoint restore and
continuation, on two platforms, for two bounded fixtures, with abrupt-crash recovery explicitly false.
Nothing in the counts overstates it. What the evidence cannot support, and does not claim, is any
statement of the form "the checkpoint survives a crash": G1 through G5 are all reachable by a real
interruption and none is tested, and G6 leaves the durability mechanics verified on one platform only.

For a reader deciding whether this checkpoint design is production-grade: it is a correct atomic-publish
implementation with an honest scope statement, and it is not evidence of crash recovery. The distinction
matters because the same word, "recovery", appears in the qualification matrix row that is still marked
"Complete storage and recovery qualification" as outstanding.

## 7. Reproducing this review

```bash
git fetch https://github.com/Solizardking/Crust.git refs/pull/1095/head:refs/remotes/pr/1095
git checkout f5a06ba436
python3 -B evidence/cv-evid-02/manifest.py > evidence/cv-evid-02/results.json
python3 -B evidence/cv-evid-02/build_report.py > evidence/cv-evid-02/REPORT.md
python3 -B -m unittest research.cv15.test_durable_checkpoint -v
```

The first two commands reproduce every number and every pin in this report. The last one is the only
runtime check I ran: it is stdlib-only, takes milliseconds and passes in this environment
(Python 3.10.12), which is a different interpreter version from the owner's 3.12. It exercises the clean
publication path only, so it does not close any of G1 through G6.

## 8. What I did not do

- I did not run the three bounded fixtures. They require a locally built Agave 4.5.2 diagnostic, and the
  repository contains the diagnostic source (`research/cv15/agave_bank_inputs.rs`) but no build
  instruction, manifest or script that produces the executable whose SHA-256 the documents cite
  (171e29b4c9efc8e5… on macOS, a41fd06d20ea314d… on Linux). Those
  two digests are author-reported and I could not tie them to a reproducible build. That is a gap in the
  artifact trail rather than a wrong number.
- I did not verify the owner terminal timings (0.010s, 0.001s and similar). They are owner-reported
  wall-clock values and are not comparative benchmarks; the documents already say so.
- I did not attempt to reconstruct the Agave side of any comparison, or to check that the reference
  outputs the fixtures compare against were produced by Agave 4.5.2 rather than asserted.

## 9. Limitations of this review

This is a documentary review. It can establish that the counts agree, that the cited commits and files
exist, that the code implements what the prose describes, and where the tests stop. It cannot establish
that the fixtures actually passed on the owner's machines: that requires the runtime reproduction this
slot explicitly excludes. Where I state that a test does not cover a path, that is a statement about the
pinned code and tests, not about what the author may have run privately.

## 10. AI disclosure

This review was produced with AI assistance (an agent working under the direction of the GitHub account
`Jarvis-184`). All files, pins and numbers in it are computed by the scripts in this directory from
pinned git objects, and the reviewer checked the reasoning against the code line by line. No runtime,
network, signing or deployment was performed. Every commit in this PR carries a DCO `Signed-off-by`.
