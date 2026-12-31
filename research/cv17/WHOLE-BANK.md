# The hash of the whole bank

After each block a Solana node hashes everything: the hash of the bank before, the number of signatures, the last blockhash and a sum over every account. If two nodes get the same hash, they have the same chain. `whole_bank.py` computes that hash in Crust and compares it with the one that Agave 4.5.2 logged.

| [whole-bank-receipt.json](whole-bank-receipt.json) | |
|---|---:|
| Blocks, slots 5 to 72 | 68 |
| **Bank hashes that are the same** | **68** |
| Accounts at the end | 385 |
| The same as in Agave's snapshot of slot 72 | 385 |

Accounts hash, number of signatures, last blockhash and sum of all lamports are the same after each block too. Crust starts from Agave's snapshot of slot 4. From then on **each hash is made from Crust's own hash before it**, so one wrong byte anywhere would spoil all that follow.

`block_replay.py` already ran the 168 transactions, over 30 accounts. New here are the seven accounts that a block changes by itself: the clock, its nanoseconds, the lists of recent slots, of all slots and of recent blockhashes, the vote account, and the wallet that receives the fees.

## One input comes from Agave

The leader writes into each block at which nanosecond it closed it. The saved evidence does not have those 68 numbers. `--find-times` finds them by trying: it goes back from the log line, at most 60 milliseconds, until Agave's accounts hash comes out. **So the times are not independent of Agave**, and the receipt says so.

This cannot hide a wrong rule. A search over 60 million numbers cannot make a wrong 256-bit hash come out right. The time of slot 72 is also in the last snapshot, where the search does not look, and it is the one that was found.

At first slot 48 had no answer. No time seemed to fit, and other rules for the vote account did not either. The rules were right: the search lost one piece in 33, and the time was in a lost one. A test now checks that no nanosecond is left out.

## What it does not show

- **One private node.** There is no other validator, no fork and no skipped slot. The vote account follows the only pattern that such a node has, and the code stops at any other.
- The certificates that finalize a block, and who may lead it, are not checked.
- All of it is in the first epoch: no rewards, no change of stake, no features that switch on.
- Nobody voted for the first snapshot in a way that is checked here.
- Only transactions of this capture. What Crust cannot run stops the replay.
- It was run by its author, on x86-64 Linux. ARM64 and an independent review: not done.

It is not a validator, and Devnet voting stays **NO-GO**.

## Run it

```bash
python3 -m venv /tmp/crust-bank && /tmp/crust-bank/bin/pip install solders==0.29.0 zstandard blake3
```

```bash
PYTHONPATH=.:sdk/python /tmp/crust-bank/bin/python -B -m research.cv17.whole_bank | diff - research/cv17/whole-bank-receipt.json && echo same
```

```bash
PYTHONPATH=.:sdk/python /tmp/crust-bank/bin/python -B -m unittest research.cv17.test_whole_bank
```

`--find-times` looks for the times again and takes all processors for some minutes.
