# Signatures eight at a time: the same replay in 5.18 seconds

**The compiled replay now takes about 5 seconds for Fang's 60 synthetic blocks, and about 15 with the way it checked signatures before.** Both were measured in turn on the same 4 shared processors. No rule got looser: each of the 1,050,000 signatures still has its own equation and its own answer, and all 60 state hashes and compute units are those of stock Agave 4.5.1.

Seconds, from [the receipt](receipts/crust-fast-signatures-small-x86_64.json), which has all eleven runs:

| | Eight lanes | One by one, `ed25519-dalek` |
|---|---|---|
| Whole program, 4 threads, median of 5 | 5.18 (4.93 to 5.23) | 15.04 (14.67 to 15.65) |
| Of that, reading blocks and checking signatures | about 2.5 | about 12.3 |
| Whole program, 1 thread, one run | 16.30 | 51.90 in [the run before](receipts/crust-fast-small-x86_64.json) |

Signatures were four fifths of the time. Now they and the reading of blocks are half.

## The rule

Agave uses `verify_strict`. A signature (R, s) of a key A is good if

1. s is less than the order of the group,
2. neither A nor R is a point of small order,
3. the encoding of `[s]B - [k]A` is exactly R, where k is the SHA-512 of R, A and the message.

[`sig.rs`](fast/src/sig.rs) asks the same of eight signatures at once, with the AVX-512 instructions for whole numbers of 52 bits. The lanes share instructions, not results. This is not batch verification, which checks one random sum for many signatures and can answer differently for some made by an attacker.

What makes it fast:

- eight lanes for the curve and for SHA-512
- a small table for each key, because a trader signs about 44 times; it halves the doublings
- one inversion for many points at the end

If a lane does not accept a signature, `verify_strict` of the library decides. So a mistake in the lanes cannot refuse a good signature. In these blocks that never happened. On a processor without the instructions the library does everything, and `--plain-signatures` asks for that.

## How it was tested

A mistake that *accepts* a bad signature would be the dangerous one, so the tests ask the lanes alone, without the library behind them:

- **40,000 signatures** in ten kinds, against `verify_strict`: good ones, single changed bits, s plus the order of the group, R with the other sign, keys and R with a part of small order, a neutral R in its usual and in an unusual encoding. All 40,000 answers are the same. 1,711 of those with a part of small order are good ones, which a sloppy formula would get wrong.
- Multiplication, squaring, sums and inverses against plain byte arithmetic, also with the largest limbs that can occur; the digits of scalars; SHA-512 against the library for lengths up to 597 bytes; keys in unusual encodings.
- **Six bugs planted by hand** in `sig.rs`. Five were caught at once. One was not: a lane that ignored the last byte of R. The tests now have signatures made for that, and all six are caught.
- The 13 planted mistakes in blocks are refused both ways, for the same reasons, and the 2,954 changed swaps of [CRUST-FAST.md](CRUST-FAST.md) come out as before.

## What it does not say

- **It is new cryptographic code, written by hand, tested and not proved.** Nobody else has reviewed it. It should not guard anything real before that.
- It is no race. Fang did not run, Agave's 34 s in M1 came from another clock and other work, and this program reads the whole window first. The receipt says `comparable: false`.
- The gain needs a processor with AVX-512 IFMA. Others, ARM64 among them, get the old speed, and that path was not run on ARM64.
- The tables help because the same traders come back. With keys that sign only once, the gain would be smaller.
- It handles public data only and takes no care to hide timing. Never use it to sign.
- Everything under "What it does not say" in [CRUST-FAST.md](CRUST-FAST.md) still holds.

## Again

As in [CRUST-FAST.md](CRUST-FAST.md): build and test `fast/`, then run `crust_fast.py`. It now runs both ways in turn.

No new package was added, and no code was copied. The formulas are those of Hisil, Wong, Carter and Dawson (2008) for twisted Edwards curves.
