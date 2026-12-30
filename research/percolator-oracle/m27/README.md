# M27: the market stops when its price is old

Stacked on M26 ([#1246](https://github.com/Solizardking/Crust/pull/1246)). M26 found that our Percolator market goes on without a fresh price: about 14 seconds after the last one it takes cranks with an old price and moves on its own average. M27 closes that in the program itself, with a patch to the pinned wrapper. **It is a patch to somebody else's program, for research. Nothing was sent to a public network. Devnet and mainnet stay NO-GO.**

## The rule

No trade, no profit payout and no withdrawal from insurance happens on a price older than the market's own limit (30 seconds here). The program compares the time inside the report that is in force with the network's clock. The caller supplies neither.

| While the price is too old | Before | Now |
|---|---|---|
| Trade, batch trade, trade through a matcher | accepted | refused with 27 |
| Turn profit into capital, if any open position has an old price | accepted | refused with 27 |
| Reduce a position alone | accepted | refused with 21 |
| Take insurance or backing out of an asset with open positions | accepted | refused with 27 |
| Crank with the old report | accepted after 60 slots | refused with 27 |
| **Withdraw capital without a position, deposit** | works | **works** |

A new report opens the market again, but only once the price has caught up with it. The program moves its price in small steps, so after a long gap it still trails the report for a while. Until then the market stays closed.

A pause must end. So the program now refuses to trade until the owner has configured an exit: if no report ever comes back, the market resolves after that delay and pays out. The settings that would switch the rule off are refused too: any other "after hours" window than none, and a confidence limit of zero or above 0.50%.

[price-pause.patch](price-pause.patch) has the whole change: one line replaced and 78 added in `src/v16_program.rs`, plus its tests. It belongs to [percolator-prog](https://github.com/aeyakovenko/percolator-prog) at `121d73ae4320e5539832b96e4b8eb1d0f6c7965d`, Apache-2.0, and stays under that license. The upstream authors have not seen or approved it.

## What was checked

| Check | Result |
|---|---|
| Two v3 builds in different folders | same bytes, `0b123066…698e63` ([build.json](build.json)) |
| Rust tests of the rule | 9 passed. The same story on the upstream program trades on a price 5,000 seconds old |
| Each guard removed in turn ([guards.py](guards.py)) | 8 of 8 noticed by a test |
| Random calls beside the upstream program | 2,825 calls. 2,589 had the same result and state, 236 were stopped for an old price, nothing else differed |
| Random cranks beside M24's model, v3 file | 36,000, no difference ([receipt.json](receipt.json)) |
| Two traders, v0 file beside v3 file | same errors and account bytes in all 454 steps |
| Private Agave 4.5.2 cluster with Devnet's features and real signed prices | 51 transactions, all as expected ([rehearsal.json](rehearsal.json)) |
| Each of our calls on that cluster repeated in LiteSVM | same error, compute units and bytes |
| Upstream's own tests | see below |

**Upstream's own tests do not all pass, and they should not.** Most of them open a market without a live feed or an exit, trade there, and expect that to work. The patch refuses exactly that.

| Upstream suite | Upstream program | Patched program |
|---|---:|---:|
| Unit tests, `anchor_v2_realloc_probe`, `open_issue_regressions` | 12 of 12 | 12 of 12 |
| `listing_oracle_scope` | 2 of 2 | 0 of 2, settings refused |
| `v16_program_fuzz_regressions` | 148 of 148 | 84 of 148 |
| `v16_program_stateful_fuzz` (343 tests) | stopped after 60, all passed | stopped after 32, 15 failed |
| `v16_cu` (1,625 tests) | NOT RUN | NOT RUN |

Of the 64 failures, 54 end with 27 (price too old or no live feed) and 7 with 9 (setting refused). The messages of the other 3 name no code: a scenario that no longer converges, one that fails as a whole, and one about a matcher. They look like results of the same refusals, but **each of the 64 still needs a look** by somebody who knows these tests. Behind such a refusal, a test says nothing about the rest of its story.

A trade costs about 5,000 to 6,500 compute units more than before (132,920 instead of 127,800 for the first one).

## What an operator has to know

**1. The market will pause often with the prices we have.** The mainnet report comes about once a minute, and the limit is 30 seconds. So with M26's relay the market is closed for a part of every minute. The owner has to choose: a faster source (Pyth Pro or a Hermes key), or a longer limit.

**2. Catching up takes many cranks.** With an open position the price takes at most 4 slots per crank. A gap of 40 slots needs 10 cranks, and 400 slots need 100. Twenty fit into one transaction.

**3. The last step needs an empty portfolio.** Upstream refreshes an account with a position only in the slot that took in the report. Once the network has moved on by one slot, cranks through such an account end with 22 and the market would not open. A crank through an empty portfolio has no such limit. So the operator needs one, and [rehearse.py](rehearse.py) uses it. Upstream has the same rule; the first rehearsal here failed on it.

## The warning of M26, explained

The build prints `Invalid syscall code 9`. The packaging tool checks the **whole file** as if it were program code. Eight bytes of constant data at offset 0x18f8, `85 06 00 00 09 00 00 00`, look like a call number 9. They lie before the code, which starts at 0x1978, and are never run. The code itself calls only syscalls that the network knows. The loader checks only the code and takes the file.

## What M27 does not do

- It does not take over all of M22. The market names its feed but not one fixed price account, it takes other exponents than -8, and it takes the same report twice without calling that new.
- It does not make a price right. An honest but wrong price within the limits still counts.
- Not run: funding, liquidation, several assets with positions on the cluster, a second server's view of the signer set, ARM64, and the rest of the Crust repository's tests.
- The wrapper is Rust. No Lean proof of percolator-lean covers this file.
- No independent review yet.

The newest engine upstream (`afdadecaf807ff6f39a7f752e35d0cc5b2042ae1`) is 20 commits ahead of the one locked here (`7a712baa792667be0dc99bdba779effb97108508`). Apart from one setting that only the Kani proofs use, these commits change proofs and documents, not the program. So the lock stays.

## Run it

```sh
python -m unittest research/percolator-oracle/m27/test_m27.py            # no network
```

```sh
git clone https://github.com/aeyakovenko/percolator-prog && cd percolator-prog
git checkout 121d73ae4320e5539832b96e4b8eb1d0f6c7965d && git apply PATH/TO/m27/price-pause.patch
cargo-build-sbf --tools-version v1.58 --arch v3 -- --locked               # another folder for --tools-version v1.52 --arch v0
```

```sh
cd research/percolator-oracle/m27
PYTHONPATH=../../..:../../../sdk/python python compare.py V3.so V0.so UPSTREAM-V3.so
python rehearse.py --tools FOLDER/WITH/agave-4.5.2 --elf V3.so --output NEW/FOLDER
```

The Rust tests run with `cargo test --test crust_price_pause` after the v0 build. Python 3.13, `solders` 0.29.0, `pycryptodome` 3.23.0. The rehearsal signs only for its own private cluster, with keys that it deletes at the end.
