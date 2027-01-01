# M35: it does not matter who is settled when

In a Percolator market every trader is settled at another moment: when they trade, when a keeper comes by, or only at the very end. Each time the program rounds
down. So could somebody gain by choosing when? **For the arithmetic of a settlement the answer is no, proved for every number of traders and every schedule.** All traders
together never get more than nothing, and the same trader under two schedules differs by about one millionth of a test dollar for each settlement at most.

Then the exact program files play the same story with different schedules, and the proved rule has to give the same results.

| | |
|---|---|
| Proved | 12 theorems and 4 small examples in [`Schedules.lean`](Schedules.lean), Lean 4.36.0, without mathlib, with Lean's usual axioms only |
| Compared with the program | 3,600 accounts in 1,080 runs of 120 different stories, **0 different** |
| Repeated | twice on the author's machine with the same bytes. By nobody else yet |
| Hosted checks | NOT RUN, GitHub does not start our jobs at the moment |

## What is proved

`d` is how many index parts times size make one atom (10^21 in the engine). An atom is a millionth of a test dollar.

| Theorem | In words |
|---|---|
| `settle_step` | One settlement: what it pays and what it keeps waiting is together what was there, less what rounding takes |
| `nothing_new` | Where the program refuses to settle because there is nothing to do, a settlement would indeed change nothing |
| `account` | One trader, any schedule: never more than the exact share. At most one atom less for each settlement, one more, and a speck for the size |
| `two_schedules` | The same trader settled seldom gets at most `m + 1` atoms more than when settled `m` times |
| `no_schedule_makes_money` | Longs and shorts equally large, each trader with a schedule of their own: everybody together gets nothing or less |
| `little_is_left` | What rounding leaves in the vault is never more than one atom for each settlement, one for each trader, and the specks |

Four examples show that the limits are real: with more longs than shorts a move does make money, settling more often can really cost an atom, and funding, which keeps its
remainder, can still differ by one atom when the size does not divide `d`.

**What was there before.** Upstream's ledger lists a proof for the funding part of one account (`KF.cadence`, `KF.carry`). This adds the price part, all accounts together with a
schedule each, and the comparison with compiled files. In that ledger I found no proof for the whole market yet. This is independent work and not reviewed by upstream.

**What it assumes.** Whole numbers without limits, so overflow is not covered. Sizes do not change between the two moments, and all positions begin at the same one. No fee, no
liquidation, no loss larger than the money, no haircut (`a_basis` stays at its start value). Short indexes are the long ones turned around; the receipt checks that in every run.

**What is not proved.** That the compiled bytes do this arithmetic. Lean computes the results from the indexes that the program itself wrote, and they are the same in 3,600 accounts.
That is a test with many cases, not a proof about the bytes, and not a proof of the whole market.

## Compared with the program

Four traders open positions. Then 6 to 29 times the price moves and funding flows. Every story is played six times: nobody is settled before the end, everybody after
every change, twice at random, each trader at a pace of their own, or one trader all the time.

| Market | Program file | Runs | Accounts | Settlements | Largest difference between two schedules | All traders together |
|---|---|---:|---:|---:|---:|---:|
| The price follows reports | M27 v3 `0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63` | 360 | 1,188 | 8,862 | 16 atoms | −62 to −2 |
| The price follows reports | M27 v0 `b5a7a8b35f0c433376a55b4e96c800fdde0eccd8a0a69f8e3de30fea2396812f` | 360 | 1,188 | 8,862 | 16 atoms | −62 to −2 |
| The price walks to a mark, with much funding | upstream v0 `f6316ec6b4d5c1d57c7ac109aaf49be33fd56539bf02d6ed5be21be528345a8c` | 360 | 1,224 | 7,962 | 16 atoms | −56 to −2 |

The second row repeats the stories of the first in another file. 18,000 pairs of schedules, in both directions, were held against `two_schedules`, and every run against the last two theorems.
For each account the money and both stored indexes had to be the same.

A check is only worth something if it notices mistakes, so six wrong rules were tried on the same 3,600 accounts:

| Wrong rule | Money differs | Money or indexes differ |
|---|---:|---:|
| What is too small for funding is lost | 2,215 | 3,600 |
| What is too small for the price waits too | 2,270 | 3,600 |
| Rounded toward zero | 3,230 | 3,240 |
| Rounded up | 3,600 | 3,600 |
| Price and funding rounded together | 2,166 | 3,600 |
| The funding index stops too early | 0 | 3,458 |

The last one never showed in the money here. Only the stored index gave it away.

## What it is good for: twelve settlements in one transaction

If the schedule does not matter, a keeper may choose the cheapest one. 48 traders, 10 price changes, three turns each way, same machine, M27 v3:

| For one price change | One in each transaction | Twelve together | |
|---|---:|---:|---|
| Transactions | 48 | 4 | 12 times fewer |
| Base fee, lamports | 240,000 | 20,000 | 12 times less |
| Compute units, at most | 5,581,715 | 5,568,515 | 0.2% less, no real gain |
| Time in LiteSVM, half are faster | 44.9 ms | 27.1 ms | only this simulator |
| Largest transaction | 330 bytes | 902 bytes | worse |
| Most compute units in one transaction | 122,755 | 1,337,665 of 1,400,000 | worse, little room |

**All accounts have the same bytes after every price change, both ways.** What gets worse:

- If the first of the twelve was settled already, the whole transaction is refused (22) and nobody is settled. The other eleven work without it. If it is the sixth, all goes through.
- A priority fee is paid for compute units, and those stay the same. So that part does not get cheaper.
- There is almost no room left. A larger account or another build may need eleven.
- **Corrected on January 1, 2027.** The last row of the table looks at the last of the ten price changes only. Over all ten the most is 127,779 for one and **1,392,246** for twelve together, so
  0.6% is left and not 4.5%. Ten together is the better choice. Everything else in the table stands. See [M36](../m36/README.md#how-many-together).

Our Devnet keeper only moves the price and settles no traders. Nothing was changed in it, and using this there needs the owner's yes.

## M34 repeated in a clean folder

From the published branch at `30cf98a59f37066f4e65724bfd7fc6c1959ff64d`, with a new Python environment and the published commands. Same author, same x86-64 machine.

| | |
|---|---|
| First try | **failed:** the install line did not name `cryptography` and `pycryptodome`. Corrected here |
| Receipt | the same bytes: 720 runs, 178,701 steps, 92,304 comparisons, 0 different |
| Tests | 6 of 6 |
| Program files built again, from a new copy of the source | all three have the same bytes |
| ARM64 | NOT RUN, there is no such machine here |

## The newest upstream code

Looked at on January 1, 2027. Nothing was taken over, and no pin was changed.

| | |
|---|---|
| [percolator](https://github.com/aeyakovenko/percolator) `afdadeca`, Apache-2.0 | The two functions modelled here, `scaled_adl_delta_fast` and `f_snap_after_settlement`, are letter for letter those of our pin `7a712baa` |
| [percolator-lean](https://github.com/aeyakovenko/percolator-lean) `dcb141e0` | The newest commit changes only the script that starts certificate runs. It keeps two runs apart. It says nothing new about a program |
| Its nine programs compiled here, with the flags of its own script | 9 of 9 have the size and SHA-256 that it publishes. Its largest, `percolator.so`: 260,608 bytes, `1c5840cd5428…`. One x86-64 machine. The same bytes, not a proof of them |
| Its certificates with a kernel proof | NOT RUN. Its script wants 150 GB of free memory, and this machine has 15 GB |
| [lean-svm](https://github.com/aeyakovenko/lean-svm) `0fd3e08e` | Newer than the version that percolator-lean uses (`7f545795`). Work on comparing meanings, not used here |

These Lean programs are other programs than the Rust files above. A certificate for one says nothing about the other.

## Run it

It needs the three program files ([how they are built](../m27/README.md)) and Lean 4.36.0. About half a minute on four cores.

```bash
pip install solders==0.29.0 pycryptodome==3.23.0 cryptography
export M27_V3_ELF=PATH/TO/patched-v3.so M27_V0_ELF=PATH/TO/patched-v0.so M24_V0_ELF=PATH/TO/upstream-v0.so PYTHONPATH="$PWD"
cd research/percolator-oracle/m35
python schedules.py "$M27_V3_ELF" "$M27_V0_ELF" "$M24_V0_ELF" > /tmp/m35.json && cmp /tmp/m35.json receipt.json
python -m unittest -v test_m35
```

Only the proof, without any program file: `lean -DwarningAsError=true Schedules.lean`. On another machine only `machine` and `python` may differ in the receipt. `python batch.py
"$M27_V3_ELF"` measures the twelve again. Times will differ, all other numbers should not.

Research with test tokens. Nothing here is a market for real money, and that stays **NO-GO**.
