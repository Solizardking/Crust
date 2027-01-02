# M39: the same step with full-width, signed numbers

[M38](../m38/README.md) proved that one small compiled program settles exactly. It had a limit: no number above 10^9, so that a product never needs more than 64 bits. Row 2 of its list of gaps said
that Percolator's numbers are wider. This is the next step: **every size and every index of 64 bits, a product of up to 128 bits, a result with a sign, and the divisor that Percolator uses.**

It is still a program that we wrote for study. **It is not Percolator's program.** M38 stays as it was.

![Source, bytes, proof, replay and passport on one page](one-page.svg)

## The statement

For every `size`, `from` and `to` from 0 to 2^64 − 1, the file `settle_wide.so` puts this number in the account, in two's complement:

```
got = ⌊ size × (to − from) / 10^21 ⌋
```

Rounded down means: a gain loses its fraction, and a loss gets one atom more. 10^21 is upstream's `10^15 × 10^6`, the divisor while nothing was cut from a side.

| | |
|---|---|
| The program | [`settle_wide.crust`](settle_wide.crust), compiled to [`settle_wide.so`](settle_wide.so): 1,784 bytes, 208 instructions, SHA-256 `5ef67c1bbbb7004309add77233ff42bb1e35a651742d4c81e5dbad277e622378` |
| Proved | [`Wide.lean`](Wide.lean): 11 theorems about exactly these bytes, Lean 4.36.0, without mathlib, Lean's usual axioms only |
| Checked by other kernels | nanoda 2,811 declarations, con-ron 2,522, leanchecker: all accepted ([bytes.json](bytes.json)) |
| Proved a second way | Crust's own checker, with Z3: the bytes do what the source says, on all 19 paths |
| Mistakes | 5 changed bits in the file and 8 wrong statements, one at a time. Lean refuses **13 of 13** |
| Compared with a real virtual machine | 2,025 calls in LiteSVM, in the proved function and with exact fractions: **0 different** ([vm.json](vm.json)) |
| By another person, on ARM64, in GitHub's own checks | **NOT RUN** |

## The theorems

| Theorem | In words |
|---|---|
| `decoded` | The text of this file is these 208 instructions. Lean decodes it byte by byte |
| `program_is` | What the file does with any memory at all, in 64-bit arithmetic |
| `answer_exactly` | That arithmetic, in pieces of 32 bits, is the one whole number above. Nothing overflows |
| `signed_is_leans` | "With a sign" means what Lean's own `Int64` means |
| `settled_exactly` | It returns 0 **if and only if** the input has the right shape. Then the right number is in the account, and no other byte has changed |
| `refused_changes_nothing` | Otherwise it returns 1 and has written nothing |
| `is_the_wide_way` | The number is the answer of `Crust.Widths.wide`, our Lean function for upstream's `wide_signed_mul_div_floor_from_k_pair` |
| `calls_are_the_model` | Any number of calls together is `Crust.Schedules.run` of M35 without funding |
| `never_more` | However often it is called, a position never gets more than its exact share, and it loses less than one atom for each call |
| `both_sides` | A long and a short of one size settle the same move: together they never gain, and lose at most one atom |
| `sample_is_settled` | One call with a loss, so none of this is empty |

**How it meets upstream.** M37 reads upstream's own Lean text and proves that `Crust.Widths.wide` is the formula stated there (`E5`), for every number. `is_the_wide_way` adds the bytes of this small program
at the other end. Upstream reports proofs that its Rust keeps that formula. We did not run those, and they are about Rust and not about compiled bytes.

## What you have to believe

| Assumption | Why it may be wrong | What we did |
|---|---|---|
| Our model of sBPF is right for the 18 kinds of instruction in this file | We wrote it. It has no step limit, and it says nothing about memory that is not there | 2,025 calls compared with LiteSVM. That is a test |
| The runtime loads this file and starts at its first instruction, with the input where `Shape` reads it | The file's header is not modeled | The same calls, and 13 wrong shapes among them |
| `Shape` is what the runtime writes for one account with 8 bytes that signs, can be written and belongs to the program | Written by hand from Solana's layout | Crust's checker has the layout written down again, by the same author |
| A caller passes the last index on and adds up the results | `calls_are_the_model` says so as a premise. The program cannot check it | Nothing. It is a calculator |

[`reference.py`](reference.py) says what should come out without knowing the program: it looks for the largest whole number that is not above the exact fraction. It is by the same author.

## What the compiler could not do before

The first version of this program did not compile: "needs more registers than sBPF has". Only a few of its numbers are needed at once. But the small target of Crust never gave a register back after the
last use of a name. It does now, and only for a program that did not fit before. All 153 files that Crust makes from the programs in this repository are the same, byte for byte, before and after.

| | |
|---|---|
| Size | 1,784 bytes. Gain and loss are two copies of the long division, because this target has no functions |
| Compute units | a gain 106, a loss 120, size zero 27. Always the same, whatever the numbers. That is with the checks of the account |
| To compile | about 0.01 seconds. Crust's own proof takes about 0.7 seconds and the Lean file 14, on one core here |
| Compared with upstream's Rust or any other program | **NOT RUN.** Nothing else here does the same work, and M38 does less. So there is no claim about speed |

## What is still missing for Percolator

| | Part | Now |
|---|---|---|
| 1 | From upstream's Rust to Solana's bytes | **No.** No tool here reads Rust and ends at compiled bytes |
| 2 | Wide numbers | **Partly.** 64-bit inputs and a 128-bit product are done here. Upstream's indexes have 128 bits and a sign, and its product has 256 |
| 3 | Another divisor, after something was cut from a side | **No.** This program has 10^21 fixed in it. The theorems of M36 and M37 cover every divisor, for the formula |
| 4 | Funding, with the mark that waits | **No.** Proved in M35 to M37 as a model |
| 5 | A position that stays in the account between calls | **No** |
| 6 | Fees, liquidations, a loss larger than the money, several assets | **No.** No model of them either |
| 7 | The same function inside the whole program | **No** |

So this is a proof about one small file. It is no certificate for Percolator, and it says nothing about a market. A market for real money stays **NO-GO**.

## M38 again, from nothing

[`recheck.py`](recheck.py) makes a new clone of one exact commit, compares every file with Git's own object and with `SHA256SUMS`, runs the milestone's proof and replay again and then 3,000 ordinary calls against
`reference.py`. [`recheck-m38-linux.json`](recheck-m38-linux.json) is that for M38, at commit `cfd44f4648487f89440eb40b21bde66380361afc`.

| M38, on | Result | Counts as independent? |
|---|---|---|
| Linux, x86-64 | The same, to the last byte of both receipts. 4 of 4 checkers accept. 3,000 more calls, 0 different, 36 or 37 compute units | **No.** The same author |
| macOS, ARM64 | **NOT RUN** | |
| By another person | **NOT RUN** | |

A new check is a new file. No record is changed afterwards.

## The passport

[`passport.py`](passport.py) writes down, for one published commit, which source, which bytes, which exact statements, which assumptions and which recorded checks belong together. It adds fields to
`crust/proof-passport/draft-1` and changes none of the old ones ([schema](passport.schema.json)). Its ID is the SHA-256 of its file, and a file is never written over.
[`passport-m38.json`](passport-m38.json) is the one for M38: `d9d34bcd4342dfe24c372597bf8f7f6f2802a7b742f8209c535c169c7496944b`.

A passport proves nothing itself. It always says `not_run` for an independent check: a review is another file, and names the passport. Nothing was minted, and no agent tool or page shows it yet.

## Check it yourself

Lean 4.36.0 has to be on your path. Its release also has nanoda 0.4.17, con-ron, leanchecker and leanexport 3.1.0. One that you do not have is written down as not installed.

```bash
pip install solders==0.29.0 z3-solver==5.5.0 && cd research/percolator-oracle/m39
python bytes_check.py > mine.json; diff mine.json bytes.json
python vm.py > mine-vm.json; diff mine-vm.json vm.json
python -m unittest -v test_m39
```

Only the platform in Lean's version line may differ. To check a published commit from nothing instead, and get a record that you can send:

```bash
python recheck.py COMMIT m39 --by YOUR-NAME --role reviewer > record.json
```

It takes about two minutes on three cores. Then read `Shape`, `signed`, `should` and `Settles` in `Wide.lean`. A program cannot tell you whether they say what you mean. Your record counts as independent
once a maintainer has looked at it. Something that looks like a security problem does not belong in a public issue: write to the maintainers privately.
