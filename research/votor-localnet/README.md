# Real validators, judged by the proved checker

Until now the [Votor lab](../votor-lab/README.md) replayed votes from our own simulator. Here the votes come from four real Agave 4.5.2 validators on one machine, in a network that reaches nothing. They voted with keys made for the test, which lived only in memory. The repository owner approved each round.

| | Run 1 | Run 2 | Run 3 | Total |
|---|---|---|---|---|
| Votes, all accepted by the proved checker | 1,376 | 1,350 | 1,529 | **4,255** |
| Certificates with a real BLS signature, all valid | 168 | 162 | 182 | **512** |
| of them fast (80%) and slow (60% twice) | 128, 40 | 110, 52 | 136, 46 | 374, 138 |
| Signers in those certificates, all with the same vote in the log | 752 | 752 | 820 | **2,324** |
| Blocks, ids made again from raw shreds, all equal to the log | 173 | 165 | 191 | **529** |
| Slots skipped on the way | 18 | 26 | 26 | 70 |
| Last certified block back to the first, links checked | 169 | 161 | 183 | 513 |

No difference is unexplained. Every number is **author-reported**: we wrote it and we ran it, on Linux x86-64.

## What each run does

Four validators with equal stake. After each step everyone still running needs 40 new final slots.

1. All four run.
2. One stops. 75% is left, so only the slow path works: 78 slow blocks and no fast one in every run.
3. It starts again, with the vote history it had saved, and catches up.
4. The network is cut into two halves for 11 seconds. Neither half has 60%. **Nothing became final** in the last 8 of them.
5. The halves are joined. Finality goes on, on one chain.

## The harder round: crashes, a double voter, unequal stake

Five validators, each in its own process, with 30, 25, 18, 15 and 12% of the stake. They get killed with `SIGKILL`, so the process has no moment to finish or save anything. Validator 3 (15%) also loses its saved vote history four times, and then really votes twice. We made no vote by hand: that is Agave's own code without its memory.

| | Crash 1 | Crash 2 | Crash 3 | Total |
|---|---|---|---|---|
| Votes, all accepted with validator 3 declared faulty | 2,070 | 1,956 | 1,917 | **5,943** |
| Slots where validator 3 contradicted itself | 4 | 4 | 6 | **14** |
| Slots where any other validator did | 0 | 0 | 0 | **0** |
| Killed and started again | 26 | 26 | 26 | 78 |
| Votes read back from disk and sent again | 70 | 58 | 61 | 189 |
| Certificates with a real BLS signature, all valid | 196 | 167 | 180 | **543** |
| Signers in those certificates, all with the same vote in the log | 965 | 819 | 831 | **2,615** |
| Final blocks, one chain, never two in a slot | 203 | 176 | 187 | 566 |

1. All five run.
2. The network is cut, 67% against 33%. The large side goes on. The small side **made nothing final**.
3. Twelve kills at random moments, three for each of validators 0, 1, 2 and 4. Each is started again within 1.2 seconds.
4. All five are killed within 0.1 seconds and started again, twice.
5. Four times: a three-way cut, in which nobody can finalize, then validator 3 is killed, its vote history is deleted, and it starts again.

The same trace is **refused** when validator 3 has to keep the rules like the others. So the checker sees the double votes, and accepts them only because the faulty stake is under 20%.

Three things to know when you read the results:

- After it forgot, validator 3 also repeated some votes word for word. Those aren't contradictions, and the 14 slots don't count them.
- In 24 slots the votes were split between the block and a skip, right after a kill or a cut, so the block never got its own certificate. They are final only as ancestors of later final blocks, and `result.json` lists them.
- 5 of the 638 blocks are in a ledger and in no log. None of them has a certificate.

## The power cut

A killed process keeps what it gave to the system. A machine without power doesn't. Agave 4.5.2 writes the vote history to a new file and renames it before the vote leaves, but it doesn't wait until the disk has it. Its own comment says so, and names speed as the reason (`vote_history_storage.rs:189`).

So here validator 3 (15%) has an ext4 file system of its own, which Linux stops in one moment without writing what is still in memory. Then it starts again with what the disk had.

| | Agave as it is | Waits for the disk |
|---|---|---|
| Runs, power cuts | 2, 16 | 2, 16 |
| Saved votes lost per cut | 0 to 14 seconds | **nothing** |
| Slots where validator 3 contradicted itself | **15** | **0** |
| The checker, if validator 3 has to keep the rules | refuses | **accepts** |
| Votes replayed, final blocks | 2,630, 265 | 2,653, 262 |

In half of the cuts the network was in order, and in half it was cut three ways. Finality stayed on one chain, never two blocks in a slot, as the theorem says for less than 20% faulty stake. But **an honest validator counts as faulty after a power cut**.

The right column is a small wrapper around Agave's own storage (`Synced` in `crash.rs`): after the rename it syncs the file and the folder, and only then the vote leaves. We didn't measure what that costs on a real disk, and Agave left it out for speed. So this is a result to discuss, not a patch.

**With the whole disk** (two runs, one cut each) the validator also lost blocks, and it didn't come back in 20 seconds. In both runs it got everything again from the others except the four blocks that it had made itself. Agave drops every shred that the node itself signed as leader (`sigverify_shreds.rs:465`), also when it asks for a repair. It contradicted itself in 14 and 3 slots. A real operator would load a newer snapshot, which we didn't test.

## What this shows, and what not

It shows that the decisions of these real validators, in these runs, keep the rules that the lab's safety theorem needs. It also closes a gap: the log is not its own only witness, because the signatures in the blocks say the same.

- **One machine, one operator.** This is not decentralized agreement. Real delay, loss and hostile nodes are missing.
- **The trace gives a node every vote that was logged before.** Agave does not log who received what. So the checker says that each vote had a reason among the votes really cast, and not that the node had seen them. The theorem needs no more than that.
- **The double voter is forgetful, not hostile.** It doesn't choose its votes to do harm, and no leader sent two blocks for one slot. Hostile nodes are covered by the simulator only.
- **The power cut is one of the file system.** The disk itself is memory and loses nothing that it has confirmed. Real disks can. Only ext4 with its normal settings was tried, and only one validator at a time.
- **20% or more faulty stake** was not tried. The theorem promises nothing there.
- **Each block was replayed by Agave only.** Crust's own replay took no part.
- **No epoch boundary**, so the stake never changes.
- **Agave's own six cluster tests** from the old plan were not run.
- The times say nothing about a real network's speed.

**Public voting stays NO-GO.** Nothing here used a public network, an existing key or real funds.

## Check it

This builds the checkers and judges the recorded runs again. It starts no node and has no key:

```bash
sh research/votor-localnet/replay.sh /tmp/votor-localnet
```

Fifteen tests. They judge all twelve runs, and damage copies: a missing vote, a vote for another block, a signer more, another slot, another parent, another stake, the double voter declared honest, or another validator declared faulty in its place. Each must fail. **Not run yet on a Mac, on ARM64, in hosted CI, or by anyone else.**

## Start the network again

This one signs test votes, so it's a separate step and needs its own yes. It works only in an empty network namespace, and both programs refuse to start if they see any device besides loopback. Linux only. The build took about 5 GB and 10 minutes here, not the 30 GB that the [old plan](../votor-lab/localnet/PLAN.md) guessed. The first round takes 80 seconds and 1.8 GB of memory.

```bash
cargo +1.100.1 build --release --locked --manifest-path research/votor-localnet/node/Cargo.toml --target-dir /tmp/votor-node
```

```bash
unshare -rn python3 research/votor-localnet/run.py /tmp/votor-node/release/crust-local-votor /tmp/votor-run 40
```

The harder round takes 3 minutes and about 2.5 GB. The last number is the seed of the random moments:

```bash
unshare -rn python3 research/votor-localnet/run.py /tmp/votor-node/release/crash /tmp/votor-crash 24 101
```

The power cuts need root, for the mount. `power`, `synced` or `disk`, 45 to 100 seconds:

```bash
unshare -nm python3 research/votor-localnet/run.py /tmp/votor-node/release/crash /tmp/votor-power 24 401 power
```

```bash
python3 research/votor-localnet/collect.py /tmp/votor-run AGAVE_LEDGER_TOOL /tmp/votor-evidence
```

All 907 dependencies have the version in Agave's own lockfile, with Agave's four patches. Every run has new keys, so the ids differ each time. Delete the run folder afterwards.

| File | |
|---|---|
| `node/src/main.rs` | four validators in one process |
| `node/src/bin/crash.rs` | five validators in five processes, the kills and the power cuts |
| `run.py` | the isolation |
| `collect.py` | log and ledgers to evidence |
| `convert.py` | Agave's vote lines to the trace of the Votor lab |
| `judge.py` | every check |
| `evidence/*/` | the evidence, and `result.json` |

## Third-party material and licenses

The node program uses Agave 4.5.2 (Apache-2.0) as a dependency. None of its source is copied here. The log lines in the evidence are output of Agave.
