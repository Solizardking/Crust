# One source journal for the block index and the account index

`research/crust-indexer` (#1383, on main) and #1378 index blocks. `research/crust-das` (#1360, corrected in #1388) indexes accounts. Each had
its own source, its own checkpoint and its own idea of what is complete. This module puts one journal in front of both and gives them one
**envelope**. It adds no third index: it writes to `ChainIndexStore` and `DasIndexStore` as they are.

```
session  startup_account*  startup_complete  (write*  block  status)*  gap
```

| Record | What it says | What is checked |
|---|---|---|
| `session` | genesis, commitment, source hash, session id, and which accounts (or all) | a later session has to have the same chain and scope and a new id |
| `startup_complete` | the end of the accounts that a source sends first | their number and hash; one missing account and there is no start |
| `write` | the whole account after a write: owner, lamports, data, write number, and its transaction if the source knows it | numbers rise, the account is in scope, the transaction is in the block. No lamports is a closed account |
| `block` | hash, parent, transactions, and how many writes it had | the number of writes that came |
| `status` | `rooted` or `abandoned` | the parent is the last rooted block. A block on another fork is refused |
| `gap` | slots that the source says it missed | a gap is never taken back |

A slot goes to the indexes when it is rooted, and then whole. Writes of a fork that lost never reach them. The same record again changes
nothing; a different one for something already said is refused, and nothing of it is written down.

A **parent** that was never seen, a source without parents that skips a slot, a restart without parents, and no accounts at the start each
make a gap by themselves. After a gap `coverage.complete_for_its_scope` is false for good, and crustDAS refuses to answer.

**After a crash** the journal decides. A line cut short was never acted on and is removed. Both indexes are compared with the journal record
by record and brought up to it. If an index knows more than the journal, or something else, the folder is not opened. A test stops before
and after every single change of a file, opens the folder again and gets the same envelopes.

**The envelope** (`crust/index-envelope/v1`) has the genesis, the source hash and sessions, the journal's tip, the start, the block root,
the account root with its three parts, the scope, the gaps and the id of the envelope before. Its `checkpoint_id` is the hash of all that.
`asset_policy` turns it into what crustDAS checks an answer against, and `check_block` checks a block of the block index. Both need the id from
somebody you trust.

A real node can feed it through a Geyser plugin: [GEYSER.md](GEYSER.md).

## What it was run on

`run_captures.py` builds both indexes from two captures of real local nodes that were already in this repository. `receipt.json` has the result.

| | Agave 4.5.2, `research/cv_state_01` | Agave 4.3.2, `research/crust-das/fixtures` |
|---|---|---|
| Slots | 5 to 72, all 68, from the node's own snapshot of slot 4 | 10 slots between 3 and 19 |
| Transactions | 162 | not in the capture |
| Accounts | 35 named ones, 267 writes, 71 of them with their transaction | 5 token accounts and mints, 14 writes |
| Compared with | the node's own snapshot of slot 72: 32 accounts equal in lamports, owner, data, flag and rent epoch, 3 absent in both | crustDAS alone on the same file: the same three roots |
| Complete | yes, for those 35 accounts | **no**: no accounts at the start, and slots without a word. crustDAS alone takes the file's word that it is complete |

Rent epochs are not in the 4.5.2 capture. The largest number is put in, which is what Agave stores, and the snapshot of slot 72 agrees.
Write numbers are not in it either and are counted here. It was read once after each group of transactions, so a state between two
transactions of one group is not in the index.

## Where the two block indexes and this one differ

| | `research/crust-indexer` (main) | #1378 (open) | Here |
|---|---|---|---|
| Blocks of the 4.5.2 capture | 68, 162 transactions | the same | the same. Its root and #1378's `index_sha256` `f3b1b410…` both come out again |
| Name of the source | hash of its two file pins | hash of its own two pins | three files are used, so it is a third hash. The block root does not contain it |
| Signature | hex | base58 or hex by record | base58 in the journal, hex in the block index |
| Version | `legacy`, `v0` | `legacy`, `0`, `1` | as on main. **A version 1 transaction is refused** |
| Program ids | field exists, empty for this capture | no field | passed on |
| Refused transactions | counted (6) | counted (6) | not in the journal: they are in no block |
| Checkpoint name | a row number that starts at 1 | hash of the index | hash of the envelope |
| Opening a file with another source hash | not noticed | not possible | refused by the journal |
| Holes | `slot_skips_in_range` lists them | refuses an incomplete scope | a gap, and it stays |

#1378 is not on main, so nothing of it is imported. `as_1378` writes our blocks in its form and compares the published hash. Both historic
receipts stay as they are.

## What this does not say

- **No consensus.** "Rooted" is the source's word. No vote, stake or bank hash is checked here.
- **No live source.** There is no Geyser plugin and no network in it, only the records that one would have to send.
- The accounts come from Agave. Crust did not compute them.
- An index of chosen accounts is not the chain. `asset_policy` asks for `whole_chain`, and refuses if it is not.
- Journal and indexes sit on one disk under one writer. A second one is refused (`Busy`); the system frees the folder when the process ends,
  also when it is killed. That is a lock of one machine, not of a network disk.
- The journal goes on in another file at 64 MB, is read line by line, and only hashes of decided slots stay in memory. Each envelope still
  goes over the whole of both indexes, so this is not made for mainnet yet.
- No proof covers this module. The Lean theorems in the two index folders are about their own models.

## Run it (Mac or Linux, Python 3.11 or newer, from the root of the repository)

```bash
python3 -m venv /tmp/crust-index && /tmp/crust-index/bin/pip install solders==0.29.0 zstandard blake3
```

```bash
PYTHONPATH=.:sdk/python /tmp/crust-index/bin/python -B -m unittest discover -s research/crust-index-handoff/tests -v
```

```bash
PYTHONPATH=.:sdk/python /tmp/crust-index/bin/python -B research/crust-index-handoff/run_captures.py
```

Run on x86-64 Linux with Python 3.13. ARM64 and macOS: not run.
