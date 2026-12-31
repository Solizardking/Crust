# The race over 60 blocks: Crust, Fang and Agave on one machine

**Crust was first in all seven rounds, but it is not a like-for-like win.** Crust's program can replay only this window. Fang and Agave are general engines that would also run other blocks. So [the receipt](receipts/race-small-x86_64.json) says `comparable: false`.

Seconds for 1,050,000 signed swaps in 60 synthetic blocks, on 4 shared cloud processors, without a graphics card:

| | Median of 7 | Least to most | Memory at most |
|---|---|---|---|
| Crust | 4.49 | 4.30 to 5.19 | 1.0 GB |
| Fang, without its proved checker | 6.18 | 5.96 to 6.75 | 3.3 GB |
| Agave 4.5.1 as published | 26.89 | 26.61 to 29.72 | 1.9 GB |

Within the rounds Fang took 1.22 to 1.47 times as long as Crust, and Agave 5.64 to 6.25 times. In every one of these runs all 60 state hashes, all 852,864,580 compute units and all 57,850 accounts were right.

## Why it is not like for like

What helps Crust:

- **It knows two programs and two shapes of transaction.** It stops at anything else. The others handle any program, failed transactions and much more.
- **It reads the whole window and checks every signature before the first swap**, and then gives each worker whole markets. That works only because no two markets share a trader here. The others keep to blocks, though they also read up to 64 ahead, which is all 60 here. Crust has no mode for one block at a time.
- **It leaves out checks**, such as the limits of a block and copies of swaps from before the window. The receipt lists them.
- **Fang was made for more cores.** Its authors tuned it on 16 cores. This machine has 4, and their own numbers are for a whole day of blocks.

What helps the others:

- Crust loads the state of the start on its clock (about 0.07 s) and compares the accounts at the end on it. For Fang and Agave both lie outside.
- Fang ran without its checker, with the authors' switch for measurements, `RS_CHECKED=0`. The checker needs a built Rattle, which takes hours on a bigger machine than this. The authors measured over an hour of real blocks that it costs nothing that can be seen. So this was Fang's engine, but **not Fang with its proof**. Its counters show that all swaps ran in its own machine code.

## How it was run

- The blocks are the pinned ones, byte for byte. They lie in memory.
- Each engine was tried with several settings first, twice each: 6 for Fang, 6 for Agave, 2 for Crust. The first of them are what the authors' script picks for 4 processors. The one with the lowest median went into the race, and for all three it was faster than that script's or no worse.
- One round to warm up, which does not count, then seven. Each round starts with another engine. One engine runs at a time, and before each one the free memory is written to once, as the authors do.
- Each engine keeps its own clock. The time from start to exit, taken from outside, says the same: 4.51, 6.29 and 26.98 s.
- Every process is new, so each one compiles the two programs on the clock. There was no run with programs compiled before.
- All 52 runs are in the receipt, also those of the search and the warm-up.
- Fang and Agave each refused all seven planted mistakes. Crust's 13 are in [the receipt before](receipts/crust-fast-signatures-small-x86_64.json), which is of the same program, byte for byte.

## What it does not say

- Nothing about a validator, the network, votes, or how many swaps Solana can do.
- Nothing about the authors' published times for the whole day. They come from another machine, partly with a graphics card, and Crust has not run the day: it needs 24 GB of memory.
- Not run: one block at a time, other spreads of trades, failed transactions, other programs, more than 4 cores, ARM64.
- The blocks are synthetic. They are not trades of Nasdaq.
- Crust's rules and its signature code are tested, not proved, and nobody else has reviewed them or this race.

## Again

Make the blocks, `agave`, `spin.so` and `rows.txt` as [M1-AGAVE.md](M1-AGAVE.md) says, and Crust as [CRUST-FAST.md](CRUST-FAST.md) says. `build.sh generator agave` also puts Fang's sources into `$WORK/fang`. Its engine without the checker needs neither Bazel nor Rattle; it took 6 minutes and 1 GB of disk:

```sh
(cd $WORK/fang/replay && RUSTUP_TOOLCHAIN=1.100.1 cargo build --profile fat --locked --target-dir $WORK/target/fang --features overlap,later,footer,card)
cp $WORK/target/fang/fat/replay-hour $BIN/fang
R="--bin $BIN --crust crust-fang-replay --files /dev/shm/fang-m1 --logs race --rows logs/rows.txt"
for part in tune race mistakes; do python3 benchmarks/fang-challenge/race.py $R $part; done
python3 benchmarks/fang-challenge/race_receipt.py $R --upstream rattlesnake --out receipt.json
```

It takes about 20 minutes. Nothing else should run meanwhile.

Fang, the blocks and the replay program are by Bastian Milan and the Rattlesnake authors, Apache-2.0. None of their files is copied here; their switches and thread rules are used as documented. They have no part in this and have not seen it.
