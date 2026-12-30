# CV-STATE-01: state from a local Agave snapshot, run and restarted in the Crust bank

[Issue #1247](https://github.com/Solizardking/Crust/issues/1247). It builds on the CV-17 draft `dcdb1c382921d87602edc61656fb51dcd7950a99` ([#1245](https://github.com/Solizardking/Crust/pull/1245)) and changes none of its files.

CV-17 ran 1 of 521 Devnet transactions, and named account state as the next limit. This pilot closes that gap **for one small, private chain**: it reads the state from a real Agave 4.5.2 snapshot file, runs signed transactions on it in the [CV-16](../cv16/README.md) bank, and continues after a stop.

**It is not a validator, and it does not make one ready. Devnet voting stays NO-GO.**

## Result

A private Agave 4.5.2 node on 127.0.0.1 ran 168 fixture transactions in slots 5 to 72. Crust started from the snapshot of slot 4 ([receipt.json](receipt.json)):

| | Transactions |
|---|---:|
| Offered to both | 168 |
| Run by Crust, everything the same as Agave | **162** |
| Run by Crust, something different | **0** |
| Not supported by Crust, so not run | 5 |
| Not run, because it needs an account that one of those 5 could change | 1 |

Of the 162, 110 succeed, 46 fail and keep the fee, and 6 are refused before a block. 24 blocks hold more than one transaction.

| Compared with Agave | Values |
|---|---:|
| Status, error, fee and compute units | 162 each |
| Lamports of the named accounts after each transaction, from the block | 578 |
| Lamports, owner, data and executable, read from the node after each step or group of 5, also after failures | 344 each |
| Named accounts in the snapshot of slot 72 | 23 of 23 that Crust still knows |
| Recent blockhashes at slot 72 | 73 of 73 |

The 5 unsupported ones are a Compute Budget request, a memo (a v0 program), System `allocate`, the clock as an account, and a version 0 message. Agave runs them. **Crust says "unsupported" and does not copy the result.** From then on it treats every account they could change as unknown: 7 accounts at the end.

## How the state gets in

`agave-ledger-tool` 4.5.2 writes a normal full snapshot of slot 4. [snapshot.py](snapshot.py) reads that archive without Agave and refuses it unless:

1. all 382 accounts add up to the lattice that the bank stores, and to the accounts hash in the file name,
2. parent hash, signature count, last blockhash and lattice give the bank hash,
3. the lamports of all accounts add up to the capitalization.

For both snapshots, the bank hash and the accounts hash are also the ones that the running node wrote to its [log](evidence/validator.log) for that slot.

[state.py](state.py) then imports only what [the manifest](evidence/manifest.json) lists:

| Imported | From the snapshot |
|---|---|
| 24 accounts | Address, lamports, owner, executable, data |
| 6 addresses that do not exist yet | The snapshot is complete, so it shows that they are absent |
| 5 programs | The file from the program's data account. Refused if someone could still change it |
| Fee and rent | The blockhash queue and the Rent sysvar |
| Recent blockhashes | The blockhash queue |

The other 348 accounts are read for the hashes and not put into the bank. `rent_epoch` is read but the bank does not have it.

**Is snapshot parsing implemented?** Yes, for one full archive of version 1.2.0, as this tool writes it. Incremental snapshots, other versions, and a chain with a hard fork are refused or not read.

**Is the snapshot authenticated?** No. The checks show that the file is whole and belongs to its bank hash. They do not show that a cluster agreed on that bank hash. That needs votes from known stake, which is outside this pilot.

## Stop and continue

A checkpoint holds the accounts, programs, blockhashes, seen transactions, unknown accounts and position, with a digest. Each result line holds the digest of the state after it.

| Run | Result |
|---|---|
| 12 new processes, one after the other | The same digest at each stop, and the same 236 lines as one run without a stop |
| 6 processes killed with SIGKILL while they save: before writing, before replacing the old file, after replacing it | Each time the last whole checkpoint is there. The next process continues from it to the same lines |
| Save and load after every one of the 236 events | The same lines |
| A checkpoint with a changed field, 12 kinds, or from another starting state | Refused |

Only killed processes were tested. Power loss and faulty disks were not. The checkpoint is a new file format; the CV-15 and CV-16 receipts are unchanged. It uses CV-15's `durable_checkpoint.py` to write files.

## Run it

Offline, from the repository root, with Python 3.13. About 5 and 15 seconds:

```bash
pip install -r research/cv_state_01/requirements.txt
export PYTHONPATH=.:sdk/python
python -B -m research.cv_state_01.pilot --output /tmp/crust-output.jsonl > /tmp/receipt.json
cmp research/cv_state_01/receipt.json /tmp/receipt.json
cmp research/cv_state_01/crust-output.jsonl /tmp/crust-output.jsonl
python -B -m unittest research.cv_state_01.test_pilot
```

To capture again, on x86_64 Linux, use the official [Agave 4.5.2 archive](https://github.com/anza-xyz/agave/releases/tag/v4.5.2) `solana-release-x86_64-unknown-linux-gnu.tar.bz2`. About 40 seconds:

```bash
sha256sum solana-release-x86_64-unknown-linux-gnu.tar.bz2     # 57705a1dc97306cdf5c43026c0b4baaa99c3b4601fc07c40dd42abc0f38a3933
python -B -m research.cv_state_01.capture --release solana-release --output /tmp/capture
python -B -m research.cv_state_01.pilot --evidence /tmp/capture
```

A new capture has other blockhashes and hashes, and blocks may order a group of 5 in another way. A second capture on a new chain gave the same counts as the first table, with 0 differences and the same results after every stop. It is not saved here.

## Pins

| What | Where |
|---|---|
| Crust commit, sources and package versions | [receipt.json](receipt.json): `crust_base_commit`, `source_sha256`, `packages` |
| Agave release, commit, archive and both programs | [manifest.json](evidence/manifest.json): `reference`. The capture refuses other files |
| The five program files | `programs_sha256`. Three are compiled from source at capture: [bin.crust](../cv11/bin.crust), [box.crust](../cv16/box.crust) and Hello. Two are built by hand from CV-16's call fixture |
| Every input file and raw log | `files_sha256` |
| Raw log of the 21 tests, from a fresh clone | [tests.log](tests.log) |
| What Crust said for each event | [crust-output.jsonl](crust-output.jsonl), `output_sha256` |

[state.py](state.py) makes every Crust result, from the snapshot and [blocks.json](evidence/blocks.json) only. Agave's answers are in another file, [agave.json](evidence/agave.json). A test deletes that file and gets the same results.

## Qualification checklist

- [x] Exact scope, and pre-state from a real local reference, with manifest and checksums
- [x] Bounded import into the Crust bank, without values from anywhere else
- [x] Independent execution, compared on status, error, fee, units, lamports, owner and data
- [x] Unsupported transactions counted, and never filled in from the reference
- [x] Checkpoint, restart in a new process, same continuation
- [x] Tests that change the inputs, the answers or a rule, and must fail
- [ ] Snapshot authenticated by votes: **not done**
- [ ] Crust's own bank hash for slot 72: **not done**. The runtime changed 7 accounts that Crust does not have: 4 sysvars, the node's identity and vote accounts, and one more System account
- [ ] Transactions of a public cluster: **not done**. These are fixtures
- [ ] Independent maintainer review: **open**

## Limits

- One machine, one operating system, one chain of 72 slots in epoch 0. No epoch change.
- Accounts named by a transaction were compared after it. The other accounts of the scope were compared once, at slot 72.
- The 6 refused transactions are simulations, because Agave does not put them into a block.
- Blocks are taken as given: transactions, order and blockhashes. Proof of history, shreds, leaders and fork choice are not checked. The leader's share of the fees is not modelled.
- The blocks contain no vote transactions. The node has a vote account of its own, as every `solana-test-validator`. This pilot does not touch it.
- The fixture keys come from public text. They were used only on 127.0.0.1. Never send anything to them.

## Origin and license

Written with AI help (Claude Code), directed and signed off by [@webski101](https://github.com/webski101). No independent review yet. Apache-2.0, like the open source part of Crust.

The rules come from reading the published Agave 4.5.2 source (Apache-2.0). No code is copied. The two snapshot archives contain ten programs that every new local chain has: Token, Token-2022, Associated Token Account, Memo 1, 3 and 4, Stake, Config, Address Lookup Table and Feature Gate. They are the unchanged files of the [`solana-program-binaries` 4.5.2](https://crates.io/crates/solana-program-binaries/4.5.2) crate, Apache-2.0.
