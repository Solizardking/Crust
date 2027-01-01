# CV-17: stop after any block, start again, same bank hashes as Agave

[WHOLE-BANK.md](WHOLE-BANK.md) replays 68 blocks in one process. An ordinary node stops and starts. So here **each of the 68 blocks gets a process of its own**. It reads what the last process saved, and the next block.

| | Result |
|---|---:|
| Blocks, processes | 68, 68 |
| Processes that read Agave's snapshot | 1, the first |
| Bank hashes that are the ones in Agave 4.5.2's log | **68 of 68** |
| Accounts at slot 72 that are the ones in Agave's snapshot | 385 of 385 |
| Starts that checked the link to the parent block | 67 |

[The receipt](clean-restart-receipt.json) comes out again in 16 seconds:

```bash
PYTHONPATH=.:sdk/python python -B -m research.cv17.clean_restart > NEW.json
```

```bash
PYTHONPATH=.:sdk/python python -B -m unittest research.cv17.test_clean_restart
```

Python 3.12 or later, with the packages in [requirements.txt](../cv_state_01/requirements.txt).

## What a process checks before it runs anything

From the accounts in the file it works out again the sum of all accounts, the bank hash, and the sum of all lamports. The newest entry of SlotHashes must be the parent, and slot, blockhash and price must be the ones in the accounts. The bank that runs the transactions must hold the same accounts and have stopped at the same block. The caller names the bank hash that it expects. **If one of these is different, the process does not start, and the file stays as it is.** The tests try 15 damaged files, two whole banks of different blocks, and a wrong, missing or unexpected hash.

## Recovery from a snapshot

Crust has the same accounts and the same hash after 68 restarts as Agave's own snapshot of slot 72. From both, 200 more empty blocks give the same 200 hashes. Agave did not run those 200, so they compare Crust with itself.

## The clock that programs see

The replay so far gave programs the clock of slot 4 in every block. **None of the 168 transactions noticed: with every byte of that clock changed, all outcomes stay the same.** So 168 of 168 says nothing about the clock. Here programs see the slot of their block and the time of the block before, as in Agave 4.5.2 (`update_clock_slot_for_alpenglow` in `runtime/src/bank.rs`). A test checks the values. That rule comes from reading the source. A chain with a transaction that reads the clock is **not run** yet.

## Not covered

- Only a clean stop. Nothing is said here about a crash or a loss of power.
- Blocks are taken as given. The snapshot is not authenticated by votes.
- The end time of each block was found by trying, see [WHOLE-BANK.md](WHOLE-BANK.md).
- One validator, one machine, epoch 0. Only run by its author. Not on a Mac.
- A checkpoint is not signed. The checks show that it is whole, not who wrote it.

It starts no node, holds no key, and does not vote. **Public voting stays NO-GO.**
