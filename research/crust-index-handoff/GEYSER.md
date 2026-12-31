# The journal, fed by a real Agave node

`geyser/` is a plugin for Agave 4.5.2. It writes down what the node tells it, one JSON line for each call, and works nothing out.
`geyser_source.py` turns the lines into the journal's records. No RPC server and no outside service is involved.

## Result

`capture.py` ran one private node on 127.0.0.1 three times over one ledger: from genesis, again from genesis, and from the node's own
snapshot of slot 102. In between, a mint and two accounts of SPL Token and of Token-2022 were opened, filled, moved, lent, frozen, burnt and
closed, and one transfer in each failed.

| | |
|---|---|
| Rooted slots in the index | 138, slot 0 included, up to slot 142. Five numbers have no block (26, 27, 137, 138, 139), and every parent is linked |
| **Bank hashes computed from the journal, equal to the node's own** | **138 of 138** |
| Accounts equal to the node's after each restart | 352 of 352, then 354 of 354 |
| A second index that starts at the snapshot | the same 354 accounts |
| Answers of crustDAS that verify for the whole chain | 354 `getAsset`, 4 `getTokenAccounts` |

A bank hash is over the one before it, the number of signatures, the blockhash and a sum over all accounts of the chain with owner, lamports,
flag and bytes. So "every account of this chain" is checked here by something that the plugin does not send: the node's log.
`run_geyser.py` checks all of this again from the files in `captures/`, and `geyser-receipt.json` is what it makes.

## What the node says, and what it does not

| | |
|---|---|
| Said | accounts at a snapshot and their end; each write with bytes, number and transaction; each block with parent and both hashes; transactions; created, processed, confirmed, rooted, dead |
| Not said | At genesis there is no start: the accounts come as writes of slot 0. After a start the node goes through its ledger again and gives writes without blocks. Nothing says on which fork they are |
| Worked out here | the accounts at the first block's parent; that the slots before a root on its fork are rooted |
| Not covered by the bank hash | the rent epoch, write numbers, which transaction made a write, and the order of transactions |
| Missing | what an account was between two instructions of one transaction |

- A new index that begins after slots without blocks is refused, unless `replayed_slots` says that the ledger has one fork.
- After a restart every account is compared with the index before a new slot is taken. If the node went further in the meantime, the index
  has a gap for good. A new index in a new folder starts a new coverage; nothing closes a gap afterwards.
- A lost transaction or block is refused or makes a gap. **A lost write is not noticed by the index itself**, only by the bank hash. The node
  gives no count of writes. A live reader needs a bank hash from somewhere to notice it, and the plugin does not get one.
- A slot whose block died and that then got another block is refused.
- The plugin writes each line before it returns, so the node waits for the disk and nothing is dropped. If the disk is full the node stops.

## What this does not say

The node's word is taken for what is rooted. No vote is checked, no transaction is executed here, and these are index roots, not Solana's.
The node was alone: the forks in the tests are made up from its blocks. Not run: several nodes, a public cluster, ARM64, macOS, sustained load.
The keys in `capture.py` come from public labels and are worth nothing. Never use them on a public cluster.

## Run it

Check the capture (Mac or Linux, with the environment from README.md):

```bash
PYTHONPATH=.:sdk/python /tmp/crust-index/bin/python -B research/crust-index-handoff/run_geyser.py
```

Build the plugin. Interface 6.0.0 and Rust 1.99.1 are the ones that Agave 4.5.2 (`cc3309b5`) was built with; with others it must not be loaded.

```bash
(cd research/crust-index-handoff/geyser && cargo build --release --locked)
```

Make a new capture with your own `solana-test-validator` 4.5.2 (on a Mac the plugin ends in `.dylib`):

```bash
/tmp/crust-index/bin/python -B research/crust-index-handoff/capture.py --validator "$(command -v solana-test-validator)" --plugin research/crust-index-handoff/geyser/target/release/libcrust_geyser_source.so --work /tmp/geyser-work --out /tmp/geyser-capture
```
