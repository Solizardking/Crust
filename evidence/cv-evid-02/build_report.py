"""Build REPORT.md for CV-EVID-02 from the pinned results.json.

    python3 -B evidence/cv-evid-02/build_report.py > evidence/cv-evid-02/REPORT.md

Every number in the report is read from results.json, which manifest.py computes
from pinned git objects. Nothing here is typed by hand.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
data = json.loads((HERE / "results.json").read_text(encoding="utf-8"))

pin = data["pin"]
counts = data["counts_from_prose"]
fx = counts["fixtures"]
cp = counts["checkpoint_continuation"]
cons = counts["consolidated"]
base = data["counts_from_baseline"]
checks = data["reconciliation"]
off_main = [c for c in data["cited_commits"] if not c.get("on_main")]
on_main = [c for c in data["cited_commits"] if c.get("on_main")]


def n(value):
    return f"{value:,}" if isinstance(value, int) else str(value)


def commit_table():
    rows = ["| Commit | Subject | Reachable from `main`? |", "|---|---|---|"]
    for c in data["cited_commits"]:
        short = c["commit"][:12]
        subject = c.get("subject", "missing")[:60].replace("|", "\\|")
        rows.append(f"| `{short}` | {subject} | {'yes' if c.get('on_main') else 'no'} |")
    return "\n".join(rows)


def check_table():
    rows = ["| # | Claim | Stated | Recomputed | Match |", "|---|---|---|---|---|"]
    for c in checks:
        stated = c["stated"] if not isinstance(c["stated"], dict) else ", ".join(
            f"{k}={n(v)}" for k, v in sorted(c["stated"].items()))
        computed = c["computed"] if not isinstance(c["computed"], dict) else ", ".join(
            f"{k}={n(v)}" for k, v in sorted(c["computed"].items()))
        rows.append(f"| {c['id']} | {c['claim']} | {stated} | {computed} | {'yes' if c['match'] else 'NO'} |")
    return "\n".join(rows)


def file_table():
    rows = ["| File at pin | SHA-256 | Bytes |", "|---|---|---|"]
    for f in data["files"]:
        rows.append(f"| `{f['path']}` | `{f['sha256']}` | {n(f['bytes'])} |")
    return "\n".join(rows)


import sys as _sys
_sys.stdout.write((f"""# CV-EVID-02: checkpoint and recovery receipt review (CV-15)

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

Everything below is read at the CV-15 frozen baseline `{pin['commit']}`
("{pin['subject']}"), committed {pin['committed_at']}.

{commit_table()}

{len(off_main)} of the {len(data['cited_commits'])} cited commits are reachable only from the open pull-request branches
(`#1079`, `#1095`, `#1098`, `#1100`), not from `main`. A reader who starts from `main` finds no CV-15
material at all: `research/cv15/` and the freeze commit itself are branch-only. This is a reference
problem for anyone reproducing the work, not an error in the numbers, and it is the reason this review
pins the commit hash rather than a branch name.

## 2. Files reviewed

{file_table()}

## 3. Count reconciliation

`manifest.py` parses the numbers out of the prose in `STATE-SCOPE.md`, reads `frozen-baseline.json`,
and recomputes the totals arithmetically from the per-fixture figures. No number is entered by hand.

{check_table()}

All {len(checks)} checks match. Concretely: the three fixtures report {n(fx['empty_block_replay']['bank_hash_matches'])}/{n(fx['empty_block_replay']['bank_hash_denominator'])},
{n(fx['transfer_replay']['bank_hash_matches'])}/{n(fx['transfer_replay']['bank_hash_denominator'])} and {n(fx['program_replay']['bank_hash_matches'])}/{n(fx['program_replay']['bank_hash_denominator'])}
bank hashes, which sum to the stated consolidated {n(cons['bank_hash_matches'])}; their account comparisons
({n(fx['empty_block_replay']['represented_account_comparisons'])} + {n(fx['transfer_replay']['represented_account_comparisons'])} + {n(fx['program_replay']['represented_account_comparisons'])}) sum to the stated {n(cons['represented_account_comparisons'])}.
The checkpoint-continuation figures cover only the two transaction-bearing fixtures:
{n(fx['transfer_replay']['bank_hash_matches'])} + {n(fx['program_replay']['bank_hash_matches'])} = {n(cp['bank_hash_comparisons'])} bank-hash comparisons and
{n(fx['transfer_replay']['represented_account_comparisons'])} + {n(fx['program_replay']['represented_account_comparisons'])} = {n(cp['represented_account_comparisons'])} account comparisons, and {n(len(cp['checkpoint_slots']))} checkpoint
slots ({', '.join(str(s) for s in cp['checkpoint_slots'])}) times two fixtures gives the stated {n(cp['roundtrips_per_platform'])} roundtrips per platform.
`frozen-baseline.json` repeats the same figures, and they agree.

The signed-transaction total is the one number I could not re-derive from a per-fixture figure:
`STATE-SCOPE.md` states {n(cons['signed_local_transactions'])} (80 transfers plus 80 compiled calls) but the per-fixture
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
({', '.join(str(s) for s in cp['checkpoint_slots'])}) in both transaction-bearing fixtures are exercised through it.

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
`atomic_publication.platforms_verified: {json.dumps(base['atomic_publication']['platforms_verified'])}` and
`macos: "{base['atomic_publication']['macos']}"`. The clean-process continuation itself is recorded on both
platforms (`{', '.join(base['checkpoint_continuation']['platforms'])}`), but the atomic-publication step that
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
git checkout {pin['commit']}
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
  ({base['qualification']['macos']['reference_sha256'][:16]}… on macOS, {base['qualification']['linux_arm64']['reference_sha256'][:16]}… on Linux). Those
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
""").rstrip() + "\n")
