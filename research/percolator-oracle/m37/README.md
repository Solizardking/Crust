# M37: our functions are upstream's own, and ten in a transaction is too many

[M36](../m36/README.md) wrote the engine's settlement functions down in Lean by hand. Were they written down right? That was tested, and it was not proved.

Upstream has its own Lean text for the same functions, and reports proofs that its Rust does exactly that. **Here it is proved that our functions are upstream's**, for every value
that the Rust types hold. And it is proved without our functions too: any code that keeps upstream's contracts settles like the model, so no schedule makes money.

| | |
|---|---|
| Proved | [`Upstream.lean`](Upstream.lean): 7 main theorems, Lean 4.36.0, without mathlib, Lean's usual axioms only |
| Read from upstream | One file, `KFModel.lean` at `afdadeca`, Apache-2.0, from your own clone. Not copied here |
| Checked by other kernels | nanoda 2,259 declarations, con-ron 1,994, leanchecker: all accepted ([upstream.json](upstream.json)) |
| Mistakes put into upstream's file | 9, one at a time. The proof fails on **9 of 9** |
| Settling on nine kinds of market | **Ten in one transaction does not always fit. Five does, with 23% room** ([workloads.json](workloads.json)) |
| By another person | **NOT RUN** |
| On ARM64, and GitHub's own checks | NOT RUN |
| Upstream's own proofs | **Not run by us.** We take its word, and say where |

## The chain now

| | Step | What we have |
|---|---|---|
| 1 | Each Rust function does what upstream's Lean text says | Upstream: proved on the Rust that its compiler sees, with a tool we did not run |
| 2 | Upstream's text and `Widths.lean` are the same | **Proved here.** `fast_is_theirs`, `wide_is_theirs`, `snap_is_theirs` |
| 3 | The function that calls them passes the right numbers | **Read by hand.** Fifty lines, and tested in M36 and M35. Upstream lists this as open |
| 4 | From there to "no schedule makes money" | Proved in M35 and M36, and here straight from the contracts: `no_schedule_makes_money_by_contract` |
| 5 | The compiled program does what the Rust says | **Missing** |

The statements, in words:

- `fast_is_theirs`, `snap_is_theirs`: the same answer as upstream's `sadRes` and `fsnapRes`, and a refusal in exactly the same cases. Only the size must be a `u128`, as it is in Rust.
- `wide_is_theirs`: the exact quotient, rounded down, as `E5` says. It answers exactly when the quotient is smaller than 2^127. Upstream's list of callers gives the same limit for the panic.
- `contracts_give_the_model`: take any code at all. If each answer has a price part as in `E5`, a funding part as in `KF.delta` and a new mark as in `KF.carry`, then it is the
  answer of the model. The contract leaves no choice about the mark.
- `ours_keeps`: there is such code, so the last statement is not empty.
- `no_schedule_makes_money_by_contract`: longs and shorts equally large, each settled as often as anybody likes. If nothing refuses, all together get nothing or less.
- `panics_are_ruled_out`: for a size up to 10^14, and any two indexes of 128 bits, the long way stays below its limit. That is the arithmetic in upstream's open rows `P13` and `P14`.
  It is not those rows: they also need that every caller checked the position first, which is `PL2`, open too.

## What has to be true, and who says so

| Assumption | Used for | Who stands for it |
|---|---|---|
| The size is above zero, and `a_basis` is above zero | all | The engine checks a position when it is opened. Upstream's row `PL2`: open |
| Both parts of `KF.delta`, `KF.carry` and `E5` hold for the Rust | `…by_contract` | Upstream. Marked proved. Not run by us |
| Rust's library for big numbers behaves as its documentation says | `E5` | Assumed by upstream |
| An overflow stops the call | step 1 | Upstream proves with these checks on and says that the deployed engine is built without them. It reports that all its proved pieces carry over |
| Every side has as much long as short | the two `no_schedule…` | The engine, for an open market. Compared in M34 and M35, not proved |
| One `a_basis`, and one size from start to end | all | Our limit. A side that was cut, and a size that changes, are not covered |

**Not covered at all:** fees, liquidations, a loss larger than the money, more than one asset, where the indexes come from, and the price itself.

## From the source to the bytes

Step 5 needs a checker that reads the compiled program. What exists today:

| Tool | What it ties together | Would it do? |
|---|---|---|
| Upstream's prover | The Rust that the compiler sees (MIR) and a statement | Ends before the last compiler step, and knows nothing of Solana's bytes |
| [lean-svm](https://github.com/aeyakovenko/lean-svm) | A program written in Lean and its bytes | Does not take Rust |
| Crust's `verify` | A Crust program and its bytes | Does not take Rust, and its numbers have 64 bits |

So nobody can do it with these tools, and we do not claim it. The smallest honest next step would be one function: `f_snap_after_settlement`, compiled alone, with its bytes proved
against `fsnapRes`. That would still say nothing about the same function inside the whole program, where the compiler may have moved it. Until then step 5 is a test: M35 compared
3,600 accounts of three program files.

## How many in one transaction

M36 measured one kind of market and marked ten. **That was too many.** Here are nine kinds, each with ten price changes, M27 v3 in LiteSVM. The book of M34 agreed with every account after every price
change, and all sizes that fit left the same bytes. "Fails" means that at least one transaction would have needed more than 1,400,000 compute units.

| Market | Settlements | Compute units of one: lowest, half below, highest | Room with 5 | 6 | 8 | 10 | 12 |
|---|---:|---|---:|---:|---:|---:|---:|
| like M35 | 480 | 95,650, 104,818, 127,779 | 57.7% | 50.3% | 33.7% | 17.1% | 0.6% |
| 12 traders | 120 | 95,650, 104,807, 127,745 | 57.7% | 50.3% | 33.7% | 17.1% | 0.6% |
| 80 traders | 800 | 96,179, 105,563, 128,754 | 57.4% | 49.9% | 33.2% | 16.5% | fails |
| very different sizes | 480 | 84,714, 105,872, 130,621 | 57.3% | 49.7% | 33.0% | 16.0% | fails |
| large price changes | 480 | 96,178, 105,577, 128,801 | 57.4% | 49.9% | 33.2% | 16.5% | fails |
| funding | 480 | 112,107, 121,278, 144,303 | 51.8% | 43.2% | 24.3% | 5.3% | fails |
| account fees | 480 | 157,722, 175,216, 190,278 | 34.3% | 21.8% | fails | fails | fails |
| trades between the price changes | 418 | 95,650, 110,130, 138,550 | 54.0% | 44.1% | 28.8% | 10.5% | fails |
| all of it | 480 | 169,643, 203,990, 236,394 | **23.0%** | 6.2% | fails | fails | fails |

And what five together saves, and what it does not:

| Market | Base fee for ten price changes, lamports | Compute units | Milliseconds, one at a time: lowest, half, highest | Five together |
|---|---:|---:|---:|---:|
| like M35 | 2,400,000 → 500,000 | 53,848,042 → 53,734,042 | 63.55, 68.79, 74.19 | 45.29, 50.7, 53.03 |
| 80 traders | 4,000,000 → 800,000 | 90,257,662 → 90,065,662 | 71.01, 77.83, 86.05 | 45.34, 52.25, 81.15 |
| all of it | 2,400,000 → 500,000 | 97,098,661 → 96,984,661 | 57.21, 62.84, 72.86 | 43.55, 46.91, 59.59 |

- **Compute units hardly change**, 0.2% at most. A priority fee is paid for those, and none was measured.
- **Account fees are the expensive part.** One settlement with them needs about 70,000 compute units more.
- If one settlement in a transaction is refused, all of them are. With five together, four others have to be sent again, and not nine.
- The times are of a simulator on one shared machine, three runs each. They swing by a third. They say nothing about a network.
- Nobody settles in batches today: our Devnet keeper only moves the price. This changes no running service.

Not measured: liquidations, several assets in one account, a full block, priority fees, a real network.

## For a reviewer

You need another machine, and you should not be the author. Linux x86-64 and a Mac with ARM64 are both welcome, and the Lean part should give the same counts on both.

```bash
pip install solders==0.29.0 pycryptodome==3.23.0 cryptography
git clone https://github.com/aeyakovenko/percolator engine && git -C engine checkout afdadecaf807ff6f39a7f752e35d0cc5b2042ae1
ENGINE=$PWD/engine PYTHONPATH=$PWD && cd research/percolator-oracle/m37
python upstream.py "$ENGINE" > mine.json; diff mine.json upstream.json
python -m unittest -v test_m37
```

It needs Lean 4.36.0 and takes two minutes. Only the platform in Lean's version line may differ. Without the other checkers it says `not_run` for them, and that is fine. The workloads need the M27 v3
program file, `0b123066…`, which [M27](../m27/README.md) builds. An ARM64 build of it is a different file with other numbers.

Then read, because a program cannot do that for you: do `Keeps` in `Upstream.lean` and the contracts of upstream say the same? Send what you ran, on what machine, the two hashes of `mine.json` and
`Upstream.lean`, and every difference. It counts as independent once a maintainer has looked at it, and not before.

Both receipts have a card in Studio's agent tools and on the passport page, as `percolator-settlement` and `percolator-workloads`. Neither is green, because nobody else has repeated them.

[REVIEW.md](REVIEW.md) is a short version for upstream. It has not been sent to anybody.

The engine and `KFModel.lean` are by the authors of `aeyakovenko/percolator`, Apache-2.0. This is independent work that they have not reviewed. Test tokens only. A market for real money stays **NO-GO**.
