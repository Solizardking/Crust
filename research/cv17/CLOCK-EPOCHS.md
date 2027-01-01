# CV-17: the clock over epochs, the same as Agave

None of the 168 recorded transactions reads the clock, and all 68 recorded blocks are in one epoch. So the replay said nothing about either. Here programs read the clock in every block, on four made-up chains that cross epochs and leave slots out. Crust works out each clock from the one before. Agave 4.5.2's own bank, with Alpenglow on, does the same by itself.

| | Same in both |
|---|---:|
| Blocks, in 27 epochs | 960 |
| Clocks: the one that programs see in a block, and the one that it leaves | 1,920 |
| Transactions: error, fee and compute units | 2,541 |
| Accounts after the blocks that name them | 4,461 |
| **Different** | **0** |

Eleven programs read it through both system calls and through the account. Two of them are locks, one until a time and one until an epoch. They said "too early" 187 times, in the same places. With a clock that is one second off, or the parent's, the locks give other results, so a wrong clock cannot hide.

## The rules

`epoch_clock.py` has them. They are easy to get wrong:

- While a block runs, programs see **its own slot and epoch, but the time at which its parent ended**.
- In the first block of an epoch, the start of the epoch is the parent's time. When that block ends, its own time replaces it. So two programs in two blocks of the same epoch can read two different starts.
- Epochs can grow from 32 slots to their full length, and that length need not be a power of two.

On the 68 recorded blocks the same rules leave the clocks that gave the 68 bank hashes, and the one in Agave's last snapshot.

## What was wrong in Crust

The comparison found one mistake in this repository's `sol_get_sysvar`, and reading Agave's source next to it found two more. All three are fixed.

| A program asks for a sysvar | Agave 4.5.2 | Crust before |
|---|---|---|
| straight into an account | the program fails | it worked |
| with an offset and a length that overflow | `ArithmeticOverflow` | "past the end", and the program went on |
| EpochSchedule, EpochRewards, SlotHashes, StakeHistory or LastRestartSlot | the sysvar | "not found". Now the bank refuses such a program, since it does not hold them |

None of the 168 recorded transactions does any of this, so 168 of 168 and the 68 bank hashes stay as they are.

## Run it

[The receipt](clock-epochs-receipt.json) comes out again in 10 seconds. The tests need no Agave:

```bash
PYTHONPATH=.:sdk/python python -B -m unittest research.cv17.test_clock_epochs
```

```bash
cargo build --release --locked --manifest-path research/cv17/agave/Cargo.toml
```

```bash
PYTHONPATH=.:sdk/python python -B -m research.cv17.clock_epochs --agave research/cv17/agave/target/release/clock_epochs > NEW.json
```

## Not covered

- The bank hash over the end of an epoch. Rewards, stakes and the fee that a validator pays for each epoch also change accounts there. [EPOCH-BOUNDARY.md](EPOCH-BOUNDARY.md) has those.
- A chain that still runs Tower. It takes its time from votes, which is another rule.
- A whole epoch without a block, and leaders chosen less than an epoch ahead. Agave's bank stopped on both, so there is nothing to compare with.
- Whether a block's time is allowed. Blocks are taken as given.
- The chains are made up. Only run by its author, on one Linux machine. Not on a Mac.

Nothing is signed, and nothing votes. The validator in Agave's bank has a public constant as its key. **Public voting stays NO-GO.**
