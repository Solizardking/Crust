# M28: a price that is young enough

M27 stops the market when its price is older than 30 seconds. With the price we had, that was much of the time. M28 looks for a faster one that needs **no new program**: the file is M27's, byte for byte.

**On Devnet since Dec 30, 2026, for tests only.** The owner gave the go-ahead before an outside review. The market is open only while an [operator](#the-nonstop-operator) runs. Without one it pauses by itself.

| Devnet | Address |
|---|---|
| Program | `65Rem2L4QbPGGZQMw1BYeBYZ4JS9t2P9btsnQq7zwXHC` |
| Market | `2TrkqjTDqkVNbaCiBrh1AfAqYq5mKG3VuonJnVofBuAj` |
| Test token | `85TQxujeGmmsjSWNsufxiexSP8pXrKgoFJB2dUNHjhka` |
| Price | `99B2bTijsU6f1GCT73HmdR7HCFFjGMBcPZY6jZ96ynrR` (Chainlink SOL/USD) |

- The file read back from Devnet has the hash of M27's file.
- **A trade would have passed in 81.9% of 138 checks** over 5 minutes, with an operator round every 15 seconds. The other checks fell into a round, while a new price came into force.
- After 35 seconds without an operator the program refused trades (error 27), and after new cranks it took them again.
- The setup transactions and the measurement are in [`devnet.json`](devnet.json).

## Which price

| Source | Key needed | A new price | Upper limit for the open time, cranks every 8 seconds |
|---|---|---|---:|
| **Chainlink on Devnet** | no | about every 3 seconds | **100%** (300 of 300 checks) |
| Pyth's public report on mainnet, which M26 copies | no | about every 52 seconds | **52.2%** (48 of 92 checks) |
| Chainlink on mainnet | no | half the gaps are 30 seconds or more, up to 3 minutes | NOT RUN, too slow |
| Pyth's own server | yes | not measured | NOT RUN, no key. [`hermes.py`](hermes.py) is tested offline only |

The two numbers come from the same test: ten minutes of real public accounts, replayed through the program in LiteSVM. **They are upper limits.** In the replay cranks take no time and the price stands still meanwhile, so Chainlink's 100% there became 81.9% on Devnet.

**Use Chainlink for the Devnet test. It does not solve mainnet.** Mainnet needs Pyth's server with a key, another fast source, or a longer limit, and that is the owner's decision.

## The replay

[`capture.py`](capture.py) recorded each account together with the Clock of the same slot. [`sources.py`](sources.py) puts both into M27's program. Two traders hold a position, an operator cranks, and at each read a trade is tried without keeping it.

| Operator cranks every | Chainlink on Devnet | Pyth's public report |
|---:|---:|---:|
| 2 seconds | 100% | 59.8% |
| 8 seconds | 100% | 52.2% |
| 20 seconds | 100% | 43.5% |
| 40 seconds | 73.7% | 29.3% |

- With Chainlink the replay stays open up to a round every 20 seconds. On Devnet a round itself mostly takes 4 to 13 seconds, so 15 is safer. At 40 the pause of M27 closes the market, as it should.
- Mainnet was read every 6 seconds, so every 2 seconds means every 6 there. The first three reads are left out, because no market can be set up with an old price.
- Pyth's column is the best case, because the price counts from the moment it is on mainnet. Copying it takes time. In a live run on a private Agave 4.5.2 cluster the market was open in **12.1%** of 347 checks over 6 minutes ([`soak-mainnet.json`](soak-mainnet.json)).
- **Do not quote the 12.1% alone.** The public server refused some of the requests in that run, partly because of our own other test, and some prices were missed. Two more runs were stopped by the server and gave no result. `soak.py` now waits and asks again, but that change has not run on a cluster.

## Chainlink on Devnet

The program already reads this account, so nobody has to bring the price there. Over the 48 minutes before 19:35 UTC on Dec 30, 2026, the longest gap between two updates was 16 seconds. In the recording the report was 0 to 3 seconds old.

The program refused another owner, a copy at another address, another kind of account, a short one, a zero or negative price, a time in the future, an older report, another price with the same time, and a report 31 seconds old. It took one that was 30 seconds old.

### What is weaker than with Pyth

- **No confidence interval.** Chainlink does not say how sure it is, so the limit of 0.50% from M22 and M27 checks nothing here. Before real money, that needs a replacement or the owner's decision.
- **Other trust.** With Pyth, everybody can check the signatures. Here the program trusts Chainlink's store program and the one writer that the account names (`5B2HHCWG82R6qCbTVdL9hfLmHbZ752qoNimqUQSbHtEd`). On Devnet one address (`7jfjtmYBmqJZ5SuJjz4TkbjiV5Hz75BuSzKTpacGf44e`) owns the account and may also replace that program.
- We know of no promise that this Devnet account stays fast. Ten good minutes are not a month.

## The nonstop operator

[`keeper/`](keeper) is a small service that cranks the price all the time. It makes a Devnet wallet of its own at its first start. Anybody may crank, so that wallet holds fees and no other right: it cannot change the market or the program, and it cannot trade. It refuses every network but Devnet, spends at most 0.4 test SOL a day, and waits when its wallet is empty. After a pause of 4,000 slots it had the market open again in one round.

It has run on Railway since Dec 30, 2026, 22:23 UTC, as `percolator-devnet-keeper` in the project `crust-landing`, at first from commit `a49c0c0a`, with no public address. Its wallet is `8WmanrF7WhxgmchRc18smXyC5cEYneqe2hnkNN2ZdsiN`. Measured from another machine after it had caught up, a trade would have passed in 41 of 41 checks over 100 seconds, and shortly after in 10 of 13 over 30 seconds; the other 3 fell into a round. That is a first look, not a long run. It used about 0.19 test SOL a day, so its 1.25 test SOL last about a week.

### Why the market still closed for 7% of the time

The status page looked 240 times in the hour before 00:29 UTC on Dec 31, 2026, and found the market open in 93.75%. All 15 refusals were error 21, none was about an old price (the oldest was 17 seconds), and all came at the start of a refresh. The operator had no error and kept 493 of 495 rounds.

The cause is the way it refreshes. The first crank stops trades, and they start again when the last one has caught up, at four slots a crank. The operator counted the cranks before it sent them, so the first transaction always came a few slots short, and the market stayed closed until the single cranks behind it had landed. The program itself gives the way out:

| Cranks in one transaction | What the program does (25 tries each) |
|---|---|
| 1 to 3 too few | takes them and refuses trades (error 21) |
| exactly enough | a trade passes at once, at the new price |
| 1 to 3 too many | refuses the whole transaction (error 22). Nothing changes, and the market stays open |

So the operator now sends seven copies with slightly too many cranks. They fail until the network has moved on to the four slots where the number is exact, and that copy does the whole refresh in one step. A closed market is still opened the old way. The 30 seconds, the daily limit, the program and the operator's rights are the same.

[`keeper/keeper_replay.py`](keeper/keeper_replay.py) runs the real operator code against the real program file, with a model of the network:

| Model of the network | The first service | `main` before this change | Now |
|---|---:|---:|---:|
| every transaction lands after 1 to 3.5 slots | 93.25% | 93.08% | **100%** |
| 5% come 1 to 8 seconds late, 2% get lost | 75.79% | 80.50% | **98.88%** |
| 20% come late, 10% get lost | 41.54% | 28.05% | **89.55%** |

**This is a model, not a measurement of Devnet.** Its first row is close to what the status page saw, which is why we trust the comparison. Fees rise in it from about 0.17 to 0.20 test SOL a day, half of the limit. The owner let the service switch on Dec 31, 2026, 01:14:41 UTC, to commit `22d37c79`.

### The fee book

The limit of 0.4 test SOL a day used to be a number in memory, and a restart set it to zero. [`keeper/fees.py`](keeper/fees.py) keeps it on the disk beside the wallet. It continues [#1293](https://github.com/Solizardking/Crust/pull/1293), which had the idea, the table of reservations and the rule that a failed transaction costs its fee too.

| When | What the book does |
|---|---|
| before a refresh | asks once for the fee, signs all seven copies here, and writes all of them down together. If one does not fit the limit, none leaves |
| after a refresh | takes the real fee of each finalized transaction, on the UTC day of its block |
| a transaction got lost | keeps its reservation, on every day, until it can never land: its blockhash is over by 150 blocks at a finalized height, and a second look 150 blocks later does not find it either. A node that is behind that height does not count |
| after each round | compares with the wallet's finalized balance. If it lacks a fee that the book does not know, the operator stops for good and only the owner can clear it |

Two things differ from #1293. It asked for the fee and the balance before each copy, 14 more requests in a refresh that has to be quick; here they are asked once. And it kept lost transactions forever. Each round looks up the 256 oldest, so after 256 lost ones no new fee would ever have been settled, and the limit would have closed the market. The balance check is what makes the release safe: a wrong one shows up as a missing fee.

The book does not hold up the market. It works in the pause after a refresh, has about 5 seconds, and what a busy server refuses comes later. A crash between the book and the network costs a reservation for a few minutes, never a fee that nobody knows. `/health` shows today's settled fees, the open ones, failed and released transactions, and a fault.

**Not on Railway yet.** The wallet there has no book, and without one the service refuses to start. With the owner's yes: stop the old deployment, then start this one with `ADOPT_WALLET` set to the wallet's address. The book begins with one fee for everything that the chain shows for that wallet today, and 64 more for what may still come.

In the model above, at the end of each of its 12 runs the book's sum was exactly what the network had charged, with 3,281 settled and 139 released transactions. The market was open as long as before in the first two networks. In the worst one it was 85.68% instead of 89.55% over those four runs, so we made 48: 78.5% (standard error 1.9) with the book and 79.7% (1.7) without. That is no difference that we can tell from chance.

    python -m unittest research/percolator-oracle/m28/keeper/test_fees.py

## The operator on Devnet

[`devnet.py`](devnet.py) deploys, sets up the market and runs the operator. It refuses mainnet and stops when 4 test SOL are spent. The local and Devnet tries showed two things that no replay had shown:

1. **A new price comes into force in steps, and trades wait for it.** Being up to date in slots is not enough.
2. **The program takes a new price only in a crank at most 4 slots behind.** Transactions reach Devnet 6 to 10 slots after they are planned, so counted cranks always fell short and the market stayed closed (error 27). It failed closed, as it should.

Now one transaction covers the known lag, and five single cranks follow it closely. In the 5 minutes that cost 0.000645 test SOL, about 0.19 a day.

[`local.py`](local.py) runs the same script on a private cluster first. [`standin/lib.rs`](standin/lib.rs) takes the place of Chainlink's program there and copies its live bytes. It checks no signer and must never go to a public network.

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

The second command prints exactly `sources.json`. `capture.py` makes new recordings, `soak.py` runs M27's market with Pyth on a private cluster, and `devnet.py watch` runs the operator and needs the key folder.

## What M28 does not do

- Nothing was sent to mainnet. On Devnet both traders are ours, the nonstop operator has only just started, and nobody else has tried it.
- The public server is trusted for the recorded bytes. A second server was not asked.
- No ARM64, no funding or liquidation, no independent review. The review of M27 is still missing, and mainnet stays NO-GO.
- The owner's own wallet has held the right to replace or close the program since Dec 30, 2026. The market's admin key, which also pays the operator, is still in the agent's session.
