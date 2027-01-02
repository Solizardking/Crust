# M38: one small program whose bytes settle like the model

[M35](../m35/README.md) proved about a model that no schedule of settlements makes money. [M37](../m37/README.md) tied that model to upstream's own Lean text. Step 5 of its chain was marked
**Missing**: nothing tied any of it to a compiled program.

Here is that step for one program of 568 bytes, which we wrote for this. **It is not Percolator's program.** For Percolator the step is still missing, and the table below says what it needs.

| | |
|---|---|
| The program | [`settle_price.crust`](settle_price.crust), compiled to [`settle_price.so`](settle_price.so): 568 bytes, 56 instructions, SHA-256 `219942320f76b8582c8bdb1e65a15c215c2b0ba8915099494c084bcb685bf62a` |
| Proved | [`Bytes.lean`](Bytes.lean): 8 theorems about exactly these bytes, Lean 4.36.0, without mathlib, Lean's usual axioms only |
| Checked by other kernels | nanoda 2,525 declarations, con-ron 2,240, leanchecker: all accepted ([bytes.json](bytes.json)) |
| Proved a second way | Crust's own checker, with Z3: the bytes do what the source says, on all 24 paths |
| Mistakes | 5 changed bits in the file and 8 wrong statements, one at a time. Lean refuses **13 of 13** |
| Compared with a real virtual machine | 1,593 calls in LiteSVM and in the proved function: **0 different** ([vm.json](vm.json)) |
| By another person, on ARM64, in GitHub's own checks | **NOT RUN** |

## What it computes

The caller gives four numbers of 64 bits: what the position had in atoms, its size, and the price index before and now. A size times one million index parts is one atom for each unit.
The answer is `had + size × (now − before) / 1,000,000`, always rounded down. So a gain loses its fraction and a loss gets one atom more.

It is a calculator. It does not remember the position and does not check who is asking. Nobody should use it for money.

## The theorems

| Theorem | In words |
|---|---|
| `decoded` | The text of this file is these 56 instructions. Lean decodes it byte by byte |
| `program_is` | What the file does with any memory at all, in 64-bit arithmetic |
| `paid_exactly` | It returns 0 **if and only if** the input has the right shape, the numbers are allowed and the right whole number fits. Then that number is in the account, and no other byte has changed |
| `refused_changes_nothing` | It always returns. If it does not return 0, it has written nothing |
| `calls_are_the_model` | Any number of calls, each with the result of the last, is `Crust.Schedules.run` of M35 without funding |
| `never_more` | However often it is called, a position never has more than its exact share, and it loses less than one atom for each call |
| `nobody_gains_together` | Longs and shorts equally large, the index of one side going up as far as the other goes down, each settled as often as anybody likes: together they never have more than before |
| `sample_is_paid` | One call that succeeds, so none of this is empty |

Allowed numbers: a size from 1 to 10^9, and both indexes up to 10^9. Their product stays below 2^64, so nothing wraps around. That is part of the proof.

## What you have to believe

| Assumption | Why it may be wrong | What we did |
|---|---|---|
| Our model of sBPF is right for the fifteen kinds of instruction in this file | We wrote it. It has no step limit, and it says nothing about memory that is not there | 1,593 calls compared with LiteSVM. That is a test |
| The runtime loads this file and starts at its first instruction, with the input where `Shape` reads it | The file's header is not modeled | The same calls, and 13 wrong shapes among them |
| `Shape` is what the runtime writes for one account with 8 bytes that signs, can be written and belongs to the program | Written by hand from Solana's layout | Crust's checker has the layout written down again, by the same author |
| A caller passes the last result on as the next `had` | `calls_are_the_model` says so as a premise. The program cannot check it | Nothing. It is a calculator |

## What is missing for Percolator

| | Part | Supported? | What it would take |
|---|---|---|---|
| 1 | Upstream's Rust, compiled | **No** | No tool here reads Rust and ends at Solana's bytes |
| 2 | Numbers of 128 and 256 bits | **No** | The engine's indexes need them. This program has 64 bits, and its limits are there for that reason |
| 3 | Funding | **No** | The mark that waits is proved in M35 as a model, and not in any bytes |
| 4 | A position that stays in the account | Tried, **NOT CERTIFIED** | A version with the position in the account compiles. Crust's checker had no answer for it after four minutes, so we stopped it |
| 5 | Fees, liquidations, a loss larger than the money, several assets | **No** | No model of them either |
| 6 | The same function inside the whole program | **No** | The compiler may move or merge it. Even a proof of the function alone would not cover that |

So this is **a proof about one small file**. It is no certificate for Percolator, and it says nothing about a market.

## Upstream today

| What | Where it was on 2 January 2027 |
|---|---|
| `aeyakovenko/percolator`, Apache-2.0 | `afdadecaf807ff6f39a7f752e35d0cc5b2042ae1`. That is the commit M37 read, so M37 still fits |
| `aeyakovenko/percolator-prog` | `121d73ae4320e5539832b96e4b8eb1d0f6c7965d`. Only looked up, not built |
| Our question about M37 | Asked on their pull request 129. **No answer yet**, and that is no agreement |

No file of theirs is in this folder. Settling five at once stays a result about the nine markets of M37 and nothing else.

## Do it again

```bash
pip install solders==0.29.0 z3-solver==5.5.0 && cd research/percolator-oracle/m38
python bytes_check.py > mine.json; diff mine.json bytes.json
python vm.py > mine-vm.json; diff mine-vm.json vm.json
python -m unittest -v test_m38
```

It needs Lean 4.36.0 and takes about a minute on three cores. Only the platform in Lean's version line may differ. A checker that you do not have says `not_run`.

Then read `Shape`, `should`, `Follows` and `Seat` in `Bytes.lean`. A program cannot tell you whether they say what you mean. If you are not the author and it gives the same on your machine, send
both files and what you ran on. It counts as independent once a maintainer has looked at it.

This has no card in Studio yet: three open drafts already change that list, and one more would clash with them. Test numbers only. A market for real money stays **NO-GO**.
