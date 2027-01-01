# M32: 240 whole lives of a market

Four traders open accounts, trade, gain, lose, take their money out and close. Then the market closes too. This happens 240 times at random, in
the exact program files of [M27](../m27/README.md), inside one process. All tokens and prices are made up, and nothing uses a network.

A separate account of the money in [`lives.py`](lives.py), the book, says what every trader must have. After each step the program's own numbers are compared
with it: **13,429 comparisons, 0 different.**

| In the 240 lives | |
|---|---:|
| Steps sent to the program | 26,804 |
| Trades | 2,714 |
| Trades that turned a long into a short, or back | 468 |
| Price changes | 2,346 |
| Settlements of one account | 4,988 |
| Gains taken | 1,211 |
| Withdrawals before the end | 178 |
| Most compute units in one step | 282,796 |
| Most left in a vault by rounding, in millionths of a token | 30 |

The same lives in the other build of the same source (v0) leave the same bytes in every account after every step.

## What is compared after every step

- Money, gains and position of each trader.
- The tokens in the vault: everything paid in, less everything paid out.
- The program's own sums: money, gains, what losers have paid in, longs, shorts. Longs and shorts are always equal.
- The vault holds at least what all traders are owed.

At the end every trader has taken all their money, one more is refused, the accounts are closed, the few tokens left by rounding are burned, and the
supply equals what the traders hold.

## Rules the book had to know

- A change is rounded down, for a gain and for a loss.
- A position needs its whole value in money, rounded up. One millionth of a unit more is refused (234 times at the limit).
- A loss is taken from the trader's money at once. A gain becomes money when the trader has no position and asks for it.
- A loss first uses up a gain that the other side owes, then one that the own side owes if all of that has been paid in, then money.
- After a price change, everybody with a position has to be settled before others can trade. Until then two traders can only make both their
  positions smaller (69 times), anything else is refused (353 times). **With many traders, somebody has to settle each of them after every price change.**
- After one trader takes a gain, the next one first needs a fresh crank of their own account.

## The proof

[`Rounding.lean`](Rounding.lean) shows, for any number of positions, why rounding cannot leave the vault short. If longs and shorts are equal, all changes
together are never more than nothing, and rounding keeps at most one unit per position. Settling twice on the way never gives more than settling once. This is about the arithmetic
of the book. That the compiled program does the same arithmetic is tested here, not proved.

## Run it

It needs the two files of M27 (see [how they are built](../m27/README.md)), and Lean 4.36.0 for the proof.

```bash
pip install solders==0.29.0
export M27_V3_ELF=PATH/TO/patched-v3.so M27_V0_ELF=PATH/TO/patched-v0.so PYTHONPATH="$PWD"
cd research/percolator-oracle/m32
python lives.py "$M27_V3_ELF" "$M27_V0_ELF" > /tmp/m32.json && cmp /tmp/m32.json receipt.json
python -m unittest -v test_lives
```

About a minute on four cores. The tests also try 16 wrong books, for example one that rounds up or one that lets a gain nobody has paid for cover a loss.
Each of them must fail.

## Not covered

- **Lives longer than 100 slots.** That is a setting of this market (`max_bankrupt_close_lifetime_slots`). Every life here ends before it.
- Funding and fees. This market has both at zero, and the test checks that they stay there.
- Liquidation, losses larger than a trader's money, insurance, several assets.
- Old prices: see M27 and [M31](../m31/README.md).
- Real price reports, a real cluster, ARM64. The price report is made up by the test, so this says nothing about a price source.
- Somebody else running it. This is the author's own run.

This is not a reason to open a market with real money.
