# The compiled replay: the same 60 state hashes in 14 seconds

**Crust now replays Fang's 60 synthetic blocks in about 14 seconds. The Python version of [M1](M1-CRUST.md) took 312.** Both ran on the same kind of 4 shared processors. Every check of the Python version is still there, and all 60 state hashes and compute units are those of stock Agave 4.5.1.

This page is about the first version. [CRUST-SIGNATURES.md](CRUST-SIGNATURES.md) makes the signatures faster. The race against Fang and Agave is in [RACE.md](RACE.md).

| | |
|---|---|
| State hash and compute units | the same as Agave for 60 of 60 blocks, 852,864,580 units |
| Swaps, and signatures of traders | 1,050,000 executed, 1,050,000 checked |
| Certificates of validators | 182 of 182 checked |
| Accounts | 57,850 of 57,850 hold what the formula says |
| Planted mistakes | 13 of 13 refused |
| Changed swaps | 2,954 tried: the Python engine never refuses one that this one accepts |

## Where the time goes

Seconds for the whole program, from reading the files to the last hash. All six runs are in [the receipt](receipts/crust-fast-small-x86_64.json).

| | 4 threads, median of 5 | 1 thread, one run |
|---|---|---|
| Whole program | 13.96 (13.88 to 14.27) | 51.90 |
| Reading blocks, and signatures of traders | about 11.3 | 44.3 |
| Swaps, and the hashes of changed accounts | about 1.8 | 6.6 |
| Certificates, the rest of each block, state hashes | about 0.7 | 0.9 |

The swaps are not the slow part: four fifths of the time go into signatures. A compiler to machine code would change little here before that does.

One thread and four threads give the same result, byte by byte.

## What runs

A Rust program in [`fast/`](fast), about 2,300 lines without its tests. Its interpreter for sBPF v3 and v0 is Crust's own; no machine code is made at run time, and no Agave or Fang code takes part.

| File | What it does |
|---|---|
| [`corpus.rs`](fast/src/corpus.rs) | reads accounts and blocks, and checks the chain of entry hashes |
| [`vm.rs`](fast/src/vm.rs) | loads and runs the two programs, and counts every unit |
| [`bank.rs`](fast/src/bank.rs) | runs the swaps: fees, rights, balances, rent, calls between programs |
| [`state.rs`](fast/src/state.rs) | the rest of a block: votes and credits, the clock, the lists of the runtime, the state hash |
| [`main.rs`](fast/src/main.rs) | puts it together, and checks signatures with `ed25519-dalek` (its strict rule, one by one) and certificates with `blst` |

It knows only what this window needs. An instruction, a syscall, a failed swap or an account rule that is not in there ends the replay; it is never skipped.

## Compared with the Python engine

The good blocks never try a refusal. So [`crust_changes.py`](crust_changes.py) takes one real swap of each of the two kinds and changes it 2,954 times: one byte, one address or one amount. Signatures are left out there, or they would refuse everything first.

- 577 still work in both engines, with the same units and the same accounts.
- 2,376 are refused by both.
- 1 works in Python and is refused here: it names an account of the runtime, which no swap needs.

## What it does not say

- **This is no race.** Agave took about 34 s in M1 for its own replay, but it does other work, was timed at another moment and by another clock. Fang did not run. The receipt says `comparable: false`.
- The program reads the whole window first and checks all signatures before the first swap. A validator does not know its next blocks, so this is no measure of a live one, and no number of transactions per second should be taken from it.
- Workers take whole markets. That works because no two markets share a trader here. It is not the general scheduler of M2, and it stops if two workers meet at an account.
- The changed swaps only run the two programs of the window. Rules that only a hostile program would break, such as making lamports from nothing, were ported but not tried.
- One synthetic window: no failed transaction, no end of an epoch, no trades of Nasdaq, no mainnet. It is no validator and casts no votes.
- Not checked, as in M1: shreds and block identifiers, and the leader schedule. Swaps from before the window and the cost limits of a block are checked since [the second race](RACE.md).
- The rules were ported by hand and are not proved. Not done: ARM64, hosted checks, a reviewer, the whole day.

## Again

Make the corpus and `logs/rows.txt` as [M1-AGAVE.md](M1-AGAVE.md) says, and take the Python packages of [M1-CRUST.md](M1-CRUST.md). Then, from the root of this repository, with Rust 1.97:

```sh
D=benchmarks/fang-challenge; export CARGO_TARGET_DIR=/dev/shm/fast-target
(cd $D/fast && cargo test --release --locked && cargo build --release --locked)
python3 $D/crust_changes.py /dev/shm/fang-m1/small /dev/shm/changes.json
(cd $D/fast && FANG_CORPUS=/dev/shm/fang-m1/small FANG_CHANGES=/dev/shm/changes.json cargo test --release --locked -- --ignored --nocapture)
python3 $D/crust_fast.py --binary $CARGO_TARGET_DIR/release/crust-fang-replay --upstream rattlesnake --corpus /dev/shm/fang-m1/small \
  --agave logs/rows.txt --agave-costs costs.txt --scratch /dev/shm/fast-try --out receipt.json
```

[RACE.md](RACE.md#again) says how `costs.txt` is made.

The replay needs about 1 GB of memory.

The blocks and the programs in them are by Bastian Milan and the Rattlesnake authors, Apache-2.0. None of their files is copied here, and they have no part in this.
