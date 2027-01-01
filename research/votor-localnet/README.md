# Four real validators, judged by the proved checker

Until now the [Votor lab](../votor-lab/README.md) replayed votes from our own simulator. Here the votes come from four real Agave 4.5.2 validators on one machine, in a network that reaches nothing. They voted with keys made for the test, which lived only in memory. The repository owner approved this start.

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

## What this shows, and what not

It shows that the decisions of these real validators, in these runs, keep the rules that the lab's safety theorem needs. It also closes a gap: the log is not its own only witness, because the signatures in the blocks say the same.

- **One machine, one process, one operator.** This is not decentralized agreement. Real delay, loss and hostile nodes are missing.
- **The trace gives a node every vote that was logged before.** Agave does not log who received what. So the checker says that each vote had a reason among the votes really cast, and not that the node had seen them. The theorem needs no more than that.
- **Nobody voted twice here.** A node that does is covered by the simulator only.
- **The validator stopped cleanly.** A crash in the middle of a write is not tested.
- **Each block was replayed by Agave only.** Crust's own replay took no part.
- **No epoch boundary**, so the stake never changes.
- **Agave's own six cluster tests** from the old plan were not run. A three-way split, unequal stake and a double-voting node are still open.
- The times say nothing about a real network's speed.

**Public voting stays NO-GO.** Nothing here used a public network, an existing key or real funds.

## Check it

This builds the checkers and judges the recorded runs again. It starts no node and has no key:

```bash
sh research/votor-localnet/replay.sh /tmp/votor-localnet
```

Ten tests. They judge the three runs, and damage copies of the first: a missing vote, a vote for another block, a signer more, another slot, another parent. Each must fail. **Not run yet on a Mac, on ARM64, in hosted CI, or by anyone else.**

## Start the network again

This one signs test votes, so it's a separate step and needs its own yes. It works only in an empty network namespace, and both programs refuse to start if they see any device besides loopback. Linux only. The build took about 5 GB and 10 minutes here, not the 30 GB that the [old plan](../votor-lab/localnet/PLAN.md) guessed. A run takes 80 seconds and 1.8 GB of memory.

```bash
cargo +1.100.1 build --release --locked --manifest-path research/votor-localnet/node/Cargo.toml --target-dir /tmp/votor-node
```

```bash
unshare -rn python3 research/votor-localnet/run.py /tmp/votor-node/release/crust-local-votor /tmp/votor-run 40
```

```bash
python3 research/votor-localnet/collect.py /tmp/votor-run AGAVE_LEDGER_TOOL /tmp/votor-evidence
```

All 907 dependencies have the version in Agave's own lockfile, with Agave's four patches. Every run has new keys, so the ids differ each time. Delete the run folder afterwards.

| File | |
|---|---|
| `node/` | the four validators and the five steps |
| `run.py` | the isolation |
| `collect.py` | log and ledgers to evidence |
| `convert.py` | Agave's vote lines to the trace of the Votor lab |
| `judge.py` | every check |
| `evidence/run-*/` | the evidence, and `result.json` |

## Third-party material and licenses

The node program uses Agave 4.5.2 (Apache-2.0) as a dependency. None of its source is copied here. The log lines in the evidence are output of Agave.
