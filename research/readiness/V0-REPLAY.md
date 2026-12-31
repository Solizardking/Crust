# V0: a clean replay of the consensus proofs

**Public voting is NO-GO.** This repeats existing work on one Linux machine. It is a rerun by the author's side, not an outside review.

31 December 2026, Linux x86_64 (kernel 6.18), 4 cores, 15 GB of memory. Lean 4.36.0, Rust 1.100.1, Python 3.12.3. Fresh checkouts of the exact commits.

| | [#1407](https://github.com/Solizardking/Crust/pull/1407) Afterglow | [#1409](https://github.com/Solizardking/Crust/pull/1409) Votor lab | [#1411](https://github.com/Solizardking/Crust/pull/1411) Tower |
|---|---|---|---|
| Commit | `7c213fc9` | `ad5867f1` | `f9579678` |
| Listed files | 2 missing, the rest match | 36 match | 13 match |
| Lean build, `leanchecker` | pass | pass | pass |
| Second kernel (`nanoda` 0.4.17) | pass | pass | pass |
| Axioms | standard three | standard three | standard three |
| Theorems we wrote | 63 | 40 | 38 |
| Rust build, offline and locked | pass | pass | pass |
| Results made again | same | same | same, byte for byte |
| Python tests | 10 of 11, then 11 with the missing files | 7 of 7 | 6 of 6 |

## What the replay found

1. **Two files were missing from #1407.** `m0/lean-audit.log` and `m0/python-tests.log` are in its hash list, but `.gitignore` skips `*.log`, so they were never committed. One test fails in a fresh checkout because of that. This branch adds the original files. They match the listed hashes, and then all 11 tests pass. The commit of #1407 itself is unchanged.
2. **Two theorem counts were too high.** #1409 said 96 theorems and #1411 said 66. Those numbers include statements that Lean generates by itself. We wrote 40 and 38.
3. **`leanchecker` 4.36.0 can crash.** With its default threads it stopped with a memory fault in 6 of 24 runs, and passed in the other 18. With one thread it passed 24 of 24. It never refused a proof. The script uses one thread. We haven't looked for the cause.

## What the proofs cover

- **#1407:** the arithmetic of Votor's certificates, and a checker for real certificate signatures against a given stake table. Not covered: whether that table is the true one, or that a certificate makes a block final.
- **#1409:** a model of Votor's voting rules, compared with Agave's own code on recorded runs. Not covered: real nodes, networks or timing.
- **#1411:** a model of classic Tower. A block with votes from 2/3 of the stake never conflicts with another while at most 4.66% misbehaves, and with 80% while at most 18% does. Mainnet no longer uses Tower for consensus.

The script repeats the hashes, the Lean builds, the kernel check and the axiom check. The Rust builds and the Python tests are in each pull request's own instructions.

## Gates

| Gate | State |
|---|---|
| Clean replay on Linux x86_64 | pass |
| Replay on an ARM64 Mac | not run |
| Outside review of the theorem statements | not run |
| Hosted CI | not run: the GitHub account is locked over billing |
| True stake table and ancestry back to a trusted start | not run |
| Vote journal that survives a crash, checked by an outsider | not run |
| Several local Agave nodes, compared with our model | not run |
| Weeks of following Devnet without voting | not run |
| **Voting on any public network** | **NO-GO** |

## Repeat it

The script is written for a Mac or Linux, and has only been run on Linux. It needs Git, Python 3 and Lean 4.36.0. It makes one new folder, downloads the repository and prints the differences.

```bash
sh research/readiness/v0-replay.sh ~/crust-v0
```

## Next: several local nodes

[The plan](https://github.com/Solizardking/Crust/pull/1409) runs six of Agave 4.5.2's own cluster tests in a network that has no way out. It makes throwaway test keys and signs test votes, so it waits for the owner's yes. Building those tests is estimated at 30 GB of disk, and this machine has 2.5 GB free, so it also needs a larger one.
