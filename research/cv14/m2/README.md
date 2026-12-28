# CV-14 M2: stored blocks, recovery, and a comparison with Agave 4.5.2

This milestone stores the local bank's blocks in SQLite, stops the process by force and continues, and compares the bank with a real Agave 4.5.2.

A block here is a group of transactions. It has no slot, votes, leader or Solana bank hash. This is not a validator.

## Run it

From the repository root, with the packages in `native/requirements-install.lock`:

```sh
PYTHONPATH=.:sdk/python python -B -m unittest research.cv14.m2.test_store
PYTHONPATH=.:sdk/python python -B -m research.cv14.m2.replay > /tmp/cv14-m2.json
cmp research/cv14/m2/receipt.json /tmp/cv14-m2.json
```

This takes about 15 seconds and needs no Agave. The tests check the bank against the saved Agave results.

To run Agave itself, use the `solana-test-validator` from the official 4.5.2 release. [`native/AGAVE-4.5.2.md`](../../../native/AGAVE-4.5.2.md) has the digests of the Linux build.

```sh
PYTHONPATH=.:sdk/python python -B -m research.cv14.m2.agave --validator PATH --output NEW_FOLDER > /tmp/agave.json
```

It starts a new local chain on 127.0.0.1, stops it again, and takes about 20 seconds. Transactions are unsigned and only simulated. On another build, only `validator_sha256` should differ from [`agave-receipt.json`](agave-receipt.json).

## Rules that changed since M1

The M1 cases on Agave 4.5.2 showed that LiteSVM in solders 0.29.0, the M1 reference, has older rules. [`bank.py`](bank.py) follows 4.5.2 as `crust/local-bank/v2`:

| Rule | M1 and LiteSVM | M2 and Agave 4.5.2 |
| --- | --- | --- |
| An account below the rent minimum | May lose lamports | May keep or gain them, or end empty (SIMD-0392) |
| The payer in that rule | Balance before the fee | Balance after the fee |
| A payer that does not exist | `AccountNotFound` | `InvalidAccountForFee` |

SIMD-0392 is a feature that each cluster activates. A new local chain has it on. This says nothing about when a public cluster has it.

## Storage

[`store.py`](store.py) writes a block in one database transaction: the transactions, their outcomes, every changed account, a digest of the complete state, and a digest that links to the block before.

- `Store.open` checks every account and digest. A changed or cut file raises `Damaged`. Nothing is repaired.
- `Store.state(n)` gives the complete state after any block.
- `Store.replay()` runs all stored transactions again and compares outcomes and states.
- An unsupported transaction stops the block, and nothing of it is stored.

The digests find mistakes and damage. They do not stop someone who rewrites the whole file.

## Evidence

[`receipt.json`](receipt.json): the 400 M1 transactions in 40 blocks. The process is killed with SIGKILL at 12 points: after a transaction, while writing, before the commit and after it, each in blocks 1, 17 and 40. Every run continues to the same state and chain digests as an uninterrupted one. One more file is stopped at all 12 points in turn.

[`agave-receipt.json`](agave-receipt.json): 446 transactions on Agave 4.5.2. These are the 33 M1 cases, 13 cases below the rent minimum, and the 400 M1 transactions, each with the accounts it starts from.

| Compared with Agave | When |
| --- | --- |
| Status, error, fee, compute units, lamports of every account | All 446 |
| Data, owner and executable of every account | The 298 that succeed. Agave does not return them for the others |

## Not shown

- Agave did not run these as consecutive blocks. That needs signed transactions.
- Power loss and faulty disks were not tested, only a killed process.
- Programs, signatures, blockhash age, duplicates and `rent_epoch` are outside the interface, as in [M1](../m1/README.md).
