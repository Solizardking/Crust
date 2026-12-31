# The race over 60 blocks: Crust, Fang and Agave on one machine

**Crust was first in all seven rounds of both races, but it is not a like-for-like win.** Crust's program can replay only this window. Fang and Agave are general engines that would also run other blocks. So [the receipt](receipts/race-one-by-one-small-x86_64.json) says `comparable: false`.

Seconds for 1,050,000 signed swaps in 60 synthetic blocks, on 4 shared cloud processors, without a graphics card. Seven rounds each:

| One block at a time | Median | Least to most | Memory at most |
|---|---|---|---|
| Crust | 4.83 | 4.65 to 5.02 | 0.5 GB |
| Fang, without its proved checker | 6.95 | 6.55 to 7.26 | 1.9 GB |
| Agave 4.5.1 as published | 28.19 | 27.22 to 29.62 | 1.4 GB |

| All 60 blocks at hand | Median | Least to most | Memory at most |
|---|---|---|---|
| Crust | 4.60 | 4.43 to 5.46 | 1.1 GB |
| Fang, without its proved checker | 6.67 | 6.34 to 6.86 | 3.3 GB |
| Agave 4.5.1 as published | 29.26 | 28.89 to 29.65 | 1.9 GB |

In the first race a block is unpacked, checked, run and its hash compared before the next one is touched. That is closer to what a validator has to do. Within its rounds Fang took 1.36 to 1.49 times as long as Crust, and Agave 5.61 to 6.15 times. In every counted run all 60 state hashes, all 852,864,580 compute units and all 57,850 accounts were right.

## What changed since the first race

The [first race](receipts/race-small-x86_64.json) had 4.49, 6.18 and 26.89 s. Its receipt stays as it is. Two things were unfair to the others then, and are gone:

- Crust had no mode for one block at a time. Now it has.
- Crust left out checks that the others do. It now refuses a swap from a block before the window, a block that costs more than 50,000,000 units and an account that costs more than 20,000,000 in one. Its cost of each block and of the costliest account in it is the one that Agave counts, for all 60.

All three engines were slower this time, the other two without any change to them, so the machine was too. Compare times within one race only.

## Why it is still not like for like

What helps Crust:

- **It knows two programs and two shapes of transaction.** It stops at anything else. The others handle any program, failed transactions and much more.
- **With all blocks at hand it checks every signature before the first swap**, and then gives each worker whole markets. That works only because no two markets share a trader here. The others keep to blocks and read up to 64 ahead, which is all 60. One block at a time takes this away. Within a block Crust still splits by market.
- **It still leaves some checks out**: block identifiers, who may lead a slot, and how many bytes a block may have. The receipt lists them.
- **Fang was made for more cores.** Its authors tuned it on 16 cores. This machine has 4, and their own numbers are for a whole day of blocks.

What helps the others:

- Crust loads the state of the start on its clock (about 0.07 s) and compares the accounts at the end on it. For Fang and Agave both lie outside.
- Fang ran without its checker, with the authors' switch for measurements, `RS_CHECKED=0`. The checker needs a built Rattle, which takes hours on a bigger machine than this. The authors measured over an hour of real blocks that it costs nothing that can be seen. So this was Fang's engine, but **not Fang with its proof**. Its counters show that all swaps ran in its own machine code.

## How it was run

- The blocks are the pinned ones, byte for byte. They lie in memory.
- Each engine was tried with several settings first, twice each, for each race on its own. The one with the lowest median went into the race.
- Fang and Agave were not changed. For one block at a time both have a switch of their authors, `ONE_BY_ONE=1`.
- One round to warm up, which does not count, then seven. Each round starts with another engine. One engine runs at a time, and before each one the free memory is written to once, as the authors do.
- **Some editing and reading of files went on on the machine during a few rounds.** No other heavy work did. All runs are in the receipt, also those of the search and the warm-up.
- Each engine keeps its own clock. The time from start to exit, taken from outside, says the same.
- Every process is new, so each one compiles the two programs on the clock. There was no run with programs compiled before.
- Fang and Agave each refused all nine planted mistakes in both races, the two new ones included. Crust refused 15 in both ways of running, see [its own receipt](receipts/crust-fast-one-by-one-small-x86_64.json).

## What it does not say

- Nothing about a validator, the network, votes, or how many swaps Solana can do.
- Nothing about the authors' published times for the whole day. They come from another machine, partly with a graphics card, and Crust has not run the day: it needs 24 GB of memory.
- Not run: other spreads of trades, failed transactions, other programs, more than 4 cores, ARM64.
- The blocks are synthetic. They are not trades of Nasdaq.
- Crust's rules and its signature code are tested, not proved, and nobody else has reviewed them or this race.

## Again

Make the blocks, `agave`, `spin.so` and `rows.txt` as [M1-AGAVE.md](M1-AGAVE.md) says, and Crust as [CRUST-FAST.md](CRUST-FAST.md) says. `build.sh generator agave` also puts Fang's sources into `$WORK/fang`. Its engine without the checker needs neither Bazel nor Rattle; it took 6 minutes and 1 GB of disk:

```sh
(cd $WORK/fang/replay && RUSTUP_TOOLCHAIN=1.100.1 cargo build --profile fat --locked --target-dir $WORK/target/fang --features overlap,later,footer,card)
cp $WORK/target/fang/fat/replay-hour $BIN/fang
R="--bin $BIN --crust crust-fang-replay --files /dev/shm/fang-m1 --logs race --rows logs/rows.txt"
for how in "" --one-by-one; do
  for part in tune race; do python3 benchmarks/fang-challenge/race.py $R $how $part; done
  python3 benchmarks/fang-challenge/race.py $R $how --later later mistakes
done
python3 benchmarks/fang-challenge/race_receipt.py $R --upstream rattlesnake --out receipt.json
```

It takes about 45 minutes. Nothing else should run meanwhile. `later` is a folder with two corpora, `0` and `1`, that `LATER` in `crust_mistakes.py` plants: a swap from before the window, and a block that costs too much.

`crust_fast.py` also wants `--agave-costs`. That is what Agave's replay program prints with one more line in its `src/main.rs`, after `steps.lap(4);`. The program in the race did not have it:

```rust
{ let t = bank.read_cost_tracker().unwrap(); let q = t.stats(); println!("COST {} {} {} {} {:?}", row.slot, q.block_cost, q.costliest_account_cost, q.transaction_count, t.get_limits()); }
```

Fang, the blocks and the replay program are by Bastian Milan and the Rattlesnake authors, Apache-2.0. None of their files is copied here; their switches and thread rules are used as documented. They have no part in this and have not seen it.
