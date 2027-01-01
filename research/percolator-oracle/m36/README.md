# M36: the same answers with the engine's own numbers

[M35](../m35/README.md) proved that nobody can gain by choosing when a position is settled. Its proof counts in whole numbers without limits. The engine does not: it
has 128 bits, a short way, a long way, and refusals. **This closes that step, in Lean.** Whenever the engine's settlement answers, it gives the answer of the model, and for
every position size it allows, with indexes up to 2^125, it does answer.

| | |
|---|---|
| Proved | [`Widths.lean`](Widths.lean): 4 main theorems and 1 example, Lean 4.36.0, without mathlib, Lean's usual axioms only |
| Checked by other kernels | nanoda 2,203 declarations, con-ron 1,941, leanchecker: all accepted ([kernels.json](kernels.json)) |
| Beside the engine's own Rust | 188,621 cases, **0 different** ([widths.json](widths.json)) |
| M35 repeated in a clean folder | New clone, new Python environment, programs built from source again: **the same receipt, byte for byte** ([clean.json](clean.json)) |
| By another person | **NOT RUN.** All of this was run by its author |
| On ARM64, and GitHub's own checks | NOT RUN. There is no ARM64 machine here, and GitHub does not start our jobs at the moment |

## From the source to the promise, one step at a time

| | Step | What we have |
|---|---|---|
| 1 | The engine's Rust text is what `Widths.lean` says | **Tested, not proved.** Translated by hand, line by line, and run beside the real functions |
| 2 | `Widths.lean` gives the answers of the model | **Proved here**, `fixed_is_model`. Also for a whole run of settlements, `run_fixed_is_model` |
| 3 | In the model no schedule makes money, and little is left over | **Proved in M35** |
| 4 | So no schedule makes money in the engine's numbers | **Proved here**, `no_schedule_makes_money_fixed` |
| 5 | The compiled program does what the Rust text says | **Missing.** Tested in M35 on 3,600 accounts |

The statements, in words. `d` is `a_basis × 10^6`, which is 10^21 for every position the engine accepts.

- `fixed_is_model`: for a size and `a_basis` above zero and any indexes, if the settlement answers with a price part, a funding part and a new funding mark, then the model
  gives exactly these.
- `fixed_answers`: for a size from 1 to 10^14, which is the engine's largest, price indexes that are less than 2^128 apart, and funding indexes up to 2^125 in both
  directions, the settlement answers. Nothing overflows and nothing refuses.
- `no_schedule_makes_money_fixed`: longs and shorts equally large, each settled as often as anybody likes. If no settlement refuses, all together get nothing or less.
- `too_far_refuses`: the limit on the funding index is needed. Further apart than 128 bits can say, the engine refuses.

**What it leaves out.** Fees, liquidations, a loss larger than the money, a side that was cut (`a_basis` is fixed), sizes that change, and where the indexes come from. The
256-bit division counts as exact division. Upstream lists a proof of that for its own code.

**What step 5 would take.** A certificate that ties these compiled bytes to these functions. The tools we know do not give one: lean-svm certifies programs that are written in
Lean, and this one is Rust. So it stays a test.

## What upstream has already

Looked at on January 1, 2027, at [percolator](https://github.com/aeyakovenko/percolator) `afdadeca`. The five pieces of source used here are letter for letter those of our pin `7a712baa`.

| In upstream's ledger | There | Here |
|---|---|---|
| `E3`, `E5`, `KF.delta`, `KF.carry`, `KF.ok`, `KF.cadence`: each function by itself, and the funding of one account | proved, on Rust that a tool translated | not repeated. We did not run those proofs |
| `P13`, `P14`: the long way cannot panic for an accepted position | attempted | `way_answers` proves the arithmetic, for our translation. It assumes size and `a_basis` are within the limits, and does not prove that every caller checked them |
| Price and funding together, all accounts, each with a schedule of their own | not found | `no_schedule_makes_money_fixed` |

Another program of the same author has the same question open. [percolator-lean#452](https://github.com/aeyakovenko/percolator-lean/issues/452) says that frequent refreshes can round away
more than a small position's funding, and names a possible fix: keep the remainder. The Rust engine does that for funding, and `settle_step` and `two_schedules` say what it
buys. That program is written in Lean and is not this one, so nothing here is a proof about it. Its newest commit is `6caf145e`, 17 after the one M35 looked at, with new bytes for four of nine
programs. We have not built those four.

## Beside the real functions

[`differential.py`](differential.py) takes the text of the functions out of `src/v16.rs` without changing a letter, compiles it with `src/wide_math.rs`, and gives both sides the same numbers.

| | |
|---|---:|
| Cases | 188,621 |
| Answered by both, the same | 166,068 |
| Refused by both: an error / a panic | 13,519 / 9,034 |
| Different | **0** |
| Inside the limits of `fixed_answers` | 130,895, none refused |

Most refusals are numbers that no market has, chosen to reach the edges. Five mistakes were put into the Lean text, one at a time. Each was noticed:

| Mistake | Cases that notice |
|---|---:|
| A loss is rounded toward zero | 90,883 |
| The long way rounds a loss toward zero | 31,370 |
| The funding mark moves one too little | 37,853 |
| The funding mark goes all the way to now | 134,722 |
| Numbers that do not fit are taken | 17,399 |

## How many together

M35 compared one settlement in a transaction with twelve. Here are the sizes between, on the same work: 48 traders, ten price changes, six turns each, M27 v3 in LiteSVM.
**All sizes leave the same bytes in every account after every price change.**

| Together | Transactions | Base fee, lamports | Most compute units in one | Room left | Largest, bytes | Milliseconds: fastest, middle, slowest |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 48 | 240,000 | 127,779 | 90.9% | 330 | 41.33, 44.86, 68.54 |
| 2 | 24 | 120,000 | 232,297 | 83.4% | 382 | 32.79, 36.59, 38.94 |
| 4 | 12 | 60,000 | 464,293 | 66.8% | 486 | 27.98, 31.54, 33.76 |
| 6 | 8 | 40,000 | 696,273 | 50.3% | 590 | 25.92, 29.32, 36.51 |
| 8 | 6 | 30,000 | 928,264 | 33.7% | 694 | 25.68, 29.21, 43.08 |
| **10** | 5 | 25,000 | 1,160,255 | 17.1% | 798 | 25.08, 28.38, 30.41 |
| 11 | 5 | 25,000 | 1,287,728 | 8.0% | 850 | 24.51, 28.16, 31.01 |
| 12 | 4 | 20,000 | 1,392,246 | 0.6% | 902 | 24.32, 28.0, 33.5 |

- **Compute units do not get cheaper**, 0.2% at most. A priority fee is paid for compute units, so that part stays. Only the base fee falls. No priority fee was measured.
- **Corrected later the same day:** this table is about one kind of market. With funding and account fees, even eight do not fit. [M37](../m37/README.md) measured nine kinds, and five is the size that fits all of them with room.
- **Twelve has no room.** One larger account, and the transaction fails. Ten costs 5,000 lamports more for 48 traders and keeps 17%.
- If the first one in a transaction was settled by somebody else already, all of them are refused ([M35](../m35/README.md)). More together means more to send again.
- The times are of a simulator on one shared machine. They say nothing about a network. All 60 of each size are in [batch-sizes.json](batch-sizes.json).

**A correction to M35.** It said that the largest transaction needs 1,337,665 compute units. That was the largest after the last price change only. Over all ten it is 1,392,246. The compute
units of all transactions together, the fees and the account bytes were right.

## M35 repeated in a clean folder

On January 1, 2027, from a new clone of `cbb701a5` and a new Python environment. The three program files were built again from upstream's source `121d73ae` and our patch.

| | |
|---|---|
| M27 v3, M27 v0, upstream x86-64 v0 | `0b123066…`, `b5a7a8b3…`, `f6316ec6…`: all three the files of M35 |
| `receipt.json`: 3,600 accounts, 1,080 runs, 0 different | made again, the same bytes |
| Tests of M35 and M34 | 8 of 8, 6 of 6 |
| `Schedules.lean` | accepted |

It was the same machine, the same author, and the Lean, Rust and Solana build tools that were already installed. So this shows that nothing was missing from the repository. It is **not**
an independent reproduction. M35's `batch.json` holds times and was not repeated byte for byte. The table above is the new measurement.

## For a reviewer

1. Use another machine, and a person who did not write this. A second run by the author does not count.
2. Read `Widths.lean` beside [the Rust](https://github.com/aeyakovenko/percolator/blob/7a712baa792667be0dc99bdba779effb97108508/src/v16.rs#L26551). Step 1 is where a mistake would hide.
3. Read the five statements. Do they say what this page says?
4. Run the commands below, and compare hashes and counts. Only times and the machine may differ.
5. Say what you ran, where, and what was different. A difference is a good result too.

```bash
pip install solders==0.29.0 pycryptodome==3.23.0 cryptography
git clone https://github.com/aeyakovenko/percolator engine && git -C engine checkout 7a712baa792667be0dc99bdba779effb97108508
ENGINE=$PWD/engine PYTHONPATH=$PWD && cd research/percolator-oracle/m36
python kernels.py | diff - kernels.json
python differential.py "$ENGINE" | diff - widths.json
python -m unittest -v test_m36
```

It needs Lean 4.36.0 and cargo. About a minute. `PYTHONPATH=../../.. python batch_sizes.py PATCHED-v3.so` measures the sizes again, and [M27](../m27/README.md) says how that file is built.

The engine is by the authors of `aeyakovenko/percolator`, Apache-2.0. This is independent work that they have not reviewed. Test tokens only. A market for real money stays **NO-GO**:
where the prices come from, whether they keep coming, and how a network orders all this are other questions, and none of them is answered here.
