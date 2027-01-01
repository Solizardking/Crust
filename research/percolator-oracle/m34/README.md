# M34: fees, funding, liquidation and a second instrument

[M32](../m32/README.md) followed whole lives of a market without fees and without funding. This adds them. Again everything is made up, runs inside one process
and uses no network, and a separate book of the money says what every number in the program must be after each step.

**720 runs of 480 different stories: 178,701 steps, 92,304 comparisons, 0 different.**

- 240 of the runs repeat a story in a second program file, to see that both files do the same.
- **360 runs go all the way to a closed market.** The other 360 end with the market open, after the last liquidation or the last trade.
- All of it was run by the author, on one machine. Nobody else has run it yet. GalleylaCryptoCurrancy [checked the recorded files, sums and limits](https://github.com/Solizardking/Crust/pull/1440#issuecomment-8283325766) of an earlier version, `ab5b0a36`, without running it. The split into runs, stories and closed markets comes from that review. Checking the hashes in this folder shows that the receipt is unchanged, not that it is right.

| Story | Program file | Runs | Markets closed | Steps | Comparisons | Most compute units in one step | Most left by rounding, in millionths of a token |
|---|---|---:|---:|---:|---:|---:|---:|
| The price follows reports. Trade fees, account fees, funding | M27 v3 | 120 | 120 | 48,183 | 29,664 | 469,176 | 258 |
| The price follows reports. Trade fees, account fees, funding | M27 v0 | 120 | 120 | 48,183 | 29,664 | 522,891 | 258 |
| The price walks to a mark. Trade fees, account fees, funding | upstream v0 | 120 | 120 | 38,215 | 14,961 | 444,198 | 107 |
| Too little money for the position: liquidation | M27 v3 | 120 | 0 | 10,707 | 3,384 | 266,183 | 53 |
| Too little money for the position: liquidation | M27 v0 | 120 | 0 | 10,707 | 3,384 | 291,556 | 53 |
| Two instruments, one purse | upstream v0 | 120 | 0 | 22,706 | 11,247 | 419,744 | 96 |

In the stories that run in both, the files of [M27](../m27/README.md) (v3 and v0) leave the same bytes in every account after every step. The third file is the unchanged upstream one of
[M24](../m24/README.md). The stories with a mark and those with two instruments run only there, because M27 refuses every trade without a fresh report (27).
So nothing here says how the M27 files treat a second instrument. The exact hashes are in
[`receipt.json`](receipt.json).

## Which operation was seen how often

Loops alone say little, so this counts what the program really answered (M27 v3, or upstream where that is the only one).

| Operation and answer | Reports | Mark | Liquidation | Two |
|---|---:|---:|---:|---:|
| Trade | 5,327 | 2,600 | 252 | 2,118 |
| Trade refused: not enough money (14) | 149 | 151 | 120 | 0 |
| Trade refused: others are not settled, or the price still walks (21) | 868 | 2,443 | 0 | 1,579 |
| Settle an account | 17,160 | 6,319 | 4,191 | 5,402 |
| Crank the market | 15,478 | 17,345 | 1,340 | 9,189 |
| New mark from the authority | 0 | 1,611 | 0 | 1,538 |
| Liquidation | 0 | 0 | 360 | 0 |
| Crank on a covered position changes nothing | 0 | 0 | 645 | 0 |
| The same, refused (22) | 0 | 0 | 695 | 0 |
| Take a gain | 1,260 | 784 | 0 | 0 |
| Take a gain refused: old look (19) | 873 | 425 | 0 | 0 |
| Withdraw | 661 | 842 | 0 | 0 |
| Withdraw refused: in a position (19) | 754 | 517 | 0 | 0 |
| Withdraw refused: more than there is (21) | 480 | 480 | 0 | 0 |
| Authority takes the fees | 110 | 107 | 0 | 0 |
| One more than the fees, refused (21) | 110 | 106 | 0 | 0 |
| One more than the vault, refused (11) | 0 | 1 | 0 | 0 |
| Close an account | 600 | 600 | 0 | 0 |
| Close the market | 360 | 339 | 0 | 0 |

Of the 120 stories with reports, 108 are longer than 100 slots. Together they last 55,184 slots.

## Rules the book had to know

- **Trade fee.** Each side pays its part of the position's value. Both the value and the fee are rounded up. It is taken after the account is settled, never more than the trader has.
- **Account fee.** So much for every slot, taken when the account is touched and after it is settled. Who withdraws exactly everything gets what is left after it. Any other amount is paid as asked, or refused.
- **Where fees go.** All of them into the market's insurance. The book and the program agree on that sum after every step, and after closing, the authority can take exactly that and not one more.
- **Funding in a market with a mark.** The price walks to the mark, a little in each slot. For each slot the rate is how far it still is from there, up to the limit in the settings. Longs pay if the mark is above.
- **Funding in a market with reports.** A new price counts from the start of the last crank's slots, and the mark only from the slot of the report. For the up to three slots in between there is funding. So how much there is depends on when somebody cranks. Our test market sets the limit to zero and has none.
- **What is left of funding** in one settlement is less than one millionth of a token. It waits for the next one and is not lost.
- **While the price walks** nobody can make a position larger.
- **Liquidation.** Below the margin one crank closes the smallest amount after which the rest is covered again, with the fee counted in. The other side shrinks by the same amount, each by their share. Above the margin a crank changes nothing.
- **Two instruments** have their own price, walk and funding. They share the trader's money and the fees.

## How much work a market is

After each price change every open position needs one settlement before anybody can open or enlarge a position. That is upstream's rule, and it is not changed here. Made by [`keeper_load.py`](keeper_load.py), M27 v3, with 5 price changes each. Times are from this one x86-64 machine, without a network.

| Traders | Cranks for one price change | Compute units | Fees in lamports, one crank per transaction | Milliseconds for one, half are faster | Bytes of all trader accounts |
|---:|---:|---:|---:|---:|---:|
| 2 | 3 | 274,128 | 15,000 | 0.79 | 19,126 |
| 4 | 5 | 495,964 | 25,000 | 0.8 | 38,252 |
| 8 | 9 | 939,640 | 45,000 | 0.84 | 76,504 |
| 16 | 17 | 1,826,990 | 85,000 | 0.8 | 153,008 |
| 32 | 33 | 3,601,705 | 165,000 | 0.79 | 306,016 |
| 64 | 65 | 7,184,229 | 325,000 | 0.8 | 612,032 |
| 80 | 81 | 8,972,324 | 405,000 | 0.79 | 765,040 |

The work grows in a straight line, and the market account stays at 3,082 bytes. **12 settlements fit in one transaction** (902 bytes, 1,177,305 compute units); 16 do not. A keeper that did this would pay a
12th of these fees. Our Devnet keeper only moves the price and settles no traders.

## The proof

[`Economics.lean`](Economics.lean) proves about the arithmetic, for all whole numbers: a fee rounded up is never too little and less than one too much; a trade moves the fees and makes nothing; the two sides of one
funding step never gain together; what waits after a settlement is worth less than one; a liquidation moves the fee, and both sides stay equal; the shares of the other side never add up to more than is open.
These are statements about the book. That the compiled program does the same is tested here, not proved.

Six theorems and one helper, checked by Lean 4.36.0 on x86-64 Linux, without `sorry`: `up_bounds`, `trade_fee_moves`, `funding_step`, `waiting_bounds`, `liquidation_moves`, `shares_fit`, and `shares_le`. They rest on
Lean's standard axioms only (`propext`, `Classical.choice`, `Quot.sound`). The test checks that list for the six, and `shares_fit` uses the helper.

## Not covered

- A trader who loses more than they have, and what the market does with that loss.
- How money and gains are divided while a trader holds both instruments. Their sum is compared, the parts are not.
- Closing a market after a liquidation, more than two instruments, payments from outside into a pot, and shares of fees for cranks.
- The market setting for how long paid-in losses stay reserved is 216,000 slots here. Our test market has 100. Longer lives under that setting are not covered.
- ARM64, a network, real prices, and a replay by somebody else.

23 wrong rules were put into the books, one at a time. Each was caught.

## Run it

It needs the two files of M27 and the upstream file of M24 (see [how they are built](../m27/README.md)), and Lean 4.36.0 for the proof. About a minute on four cores.

```bash
pip install solders==0.29.0 pycryptodome==3.23.0 cryptography
export M27_V3_ELF=PATH/TO/patched-v3.so M27_V0_ELF=PATH/TO/patched-v0.so M24_V0_ELF=PATH/TO/upstream-v0.so PYTHONPATH="$PWD"
cd research/percolator-oracle/m34
python run.py "$M27_V3_ELF" "$M27_V0_ELF" "$M24_V0_ELF" > /tmp/m34.json && cmp /tmp/m34.json receipt.json
python -m unittest -v test_economics
```

On another machine only `machine` and `python` may differ in the receipt. Any other difference is a finding, please keep the file.
