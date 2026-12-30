# M28: a price that is young enough

M27 stops the market when its price is older than 30 seconds. With the price we had, that was much of the time. M28 looks for a faster one that needs **no new program**: the file is M27's, byte for byte.

| Source | Key needed | A new price | Market open, operator cranks every 8 seconds |
|---|---|---|---:|
| **Chainlink on Devnet** | no | about every 3 seconds | **100%** (300 of 300 checks) |
| Pyth's public report on mainnet, which M26 copies | no | about every 52 seconds | **52.2%** (48 of 92 checks) |
| Chainlink on mainnet | no | half the gaps are 30 seconds or more, up to 3 minutes | NOT RUN, too slow |
| Pyth's own server | yes | not measured | NOT RUN, no key. [`hermes.py`](hermes.py) is tested offline only |

The two numbers come from the same test: ten minutes of real public accounts, replayed through the program in LiteSVM.

**Use Chainlink for the Devnet test. It does not solve mainnet.** Mainnet needs Pyth's server with a key, another fast source, or a longer limit, and that is the owner's decision.

## The replay

[`capture.py`](capture.py) recorded each account together with the Clock of the same slot. [`sources.py`](sources.py) puts both into M27's program. Two traders hold a position, an operator cranks, and at each read a trade is tried without keeping it.

| Operator cranks every | Chainlink on Devnet | Pyth's public report |
|---:|---:|---:|
| 2 seconds | 100% | 59.8% |
| 8 seconds | 100% | 52.2% |
| 20 seconds | 100% | 43.5% |
| 40 seconds | 73.7% | 29.3% |

- With Chainlink an operator must crank **at least every 20 seconds**. At 40 the pause of M27 closes the market, as it should.
- Mainnet was read every 6 seconds, so every 2 seconds means every 6 there. The first three reads are left out, because no market can be set up with an old price.
- Pyth's column is the best case, because the price counts from the moment it is on mainnet. Copying it takes time. In a live run on a private Agave 4.5.2 cluster the market was open in **12.1%** of 347 checks over 6 minutes ([`soak-mainnet.json`](soak-mainnet.json)).
- **Do not quote the 12.1% alone.** The public server refused some of the requests in that run, partly because of our own other test, and some prices were missed. Two more runs were stopped by the server and gave no result. `soak.py` now waits and asks again, but that change has not run on a cluster.

## Chainlink on Devnet

The program already reads this account, so nobody has to bring the price there. Over the 48 minutes before 19:35 UTC on Dec 30, 2026, the longest gap between two updates was 16 seconds. In the recording the report was 0 to 3 seconds old.

The program refused another owner, a copy at another address, another kind of account, a short one, a zero or negative price, a time in the future, an older report, another price with the same time, and a report 31 seconds old. It took one that was 30 seconds old.

### What is weaker than with Pyth

- **No confidence interval.** Chainlink does not say how sure it is, so the limit of 0.50% from M22 and M27 checks nothing here. Before real money, that needs a replacement or the owner's decision.
- **Other trust.** With Pyth, everybody can check the signatures. Here the program trusts Chainlink's store program and whoever may write to this account. We have not looked at who that is.
- We know of no promise that this Devnet account stays fast. Ten good minutes are not a month.

## Pyth's server

[`hermes.py`](hermes.py) fetches the newest signed price and hands on exactly the bytes that M26's relay uses. It checks signatures, sender, path to the signed root, feed and age first. It has never had a real price, because the server refuses to talk without a key (401). The tests build the answers from recorded signed prices.

The key comes from the variable `PYTH_API_KEY` and goes into one header to one host. Never put it into a file, a log or the website.

## Run it

```bash
python -m unittest research/percolator-oracle/m28/test_m28.py
```

```bash
python research/percolator-oracle/m28/sources.py --elf PATCHED-V3.so
```

The second command prints exactly `sources.json`. `capture.py` makes new recordings and `soak.py` runs a live market on a private cluster.

## What M28 does not do

- Nothing was sent to Devnet or mainnet. Chainlink's prices ran in LiteSVM only, because a private cluster has nobody who writes them.
- The public server is trusted for the recorded bytes. A second server was not asked.
- No ARM64, no funding or liquidation, no independent review. Devnet still waits for the review of M27, and mainnet stays NO-GO.
