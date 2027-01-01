# Which prices are ready, and for what

`readiness.py` reads the recorded account bytes and receipts of this repository and works out the table again. It uses no network. It is a new dossier: the frozen one of [#1333](https://github.com/Solizardking/Crust/pull/1333) stays as it is.

**Real money: NO-GO for every market.** The mainnet market is unavailable. The Devnet market runs as a test.

```bash
python3 research/percolator-oracle/readiness/readiness.py
```

## Prices

| Source | Fresh readings (at most 30 seconds old) | Oldest | States how sure it is |
|---|---:|---:|---|
| Pyth, mainnet, recorded in M28 | 55 of 95 | 56 s | yes |
| Pyth, mainnet, recorded in M30 | 57 of 100 | 52 s | yes |
| Chainlink, mainnet, recorded in M30 | 14 of 100 | 182 s | no |
| Chainlink, Devnet, recorded in M28 | 300 of 300 | 3 s | no |

Each recording is ten minutes from one server. For all four, these are still open: signatures checked in our own run, proof that the account is in a finalized block, a second server, 24 hours, the right to use the price in a product, and an outside review.

**This is what keeps the mainnet market shut.** The free on-chain accounts are too slow for a 30-second limit. The limit stays. The next step is a faster source that we may use: a paid Pyth or Chainlink feed, which the owner has to choose.

## Markets

| | Devnet, test tokens | Mainnet |
|---|---|---|
| Status | runs as a test | unavailable |
| Program on the chain is the tested file | yes | none is deployed |
| Open | 5,752 of 5,760 readings in 24 hours, longest pause 30 s, none missing | — |
| Two sources must agree | no, Chainlink alone | yes in the gate, but the gate feeds no market |
| Second watcher, outages on purpose, outside review | not run | not run |

The 24 hours are the ones before 05:38 UTC on January 1, 2027, read every 15 seconds from one place. `devnet-24h.json` is the exact answer of the public status page. The watcher saw the running market. It did not cause any outage.

## What is in here

- `evidence.py`: turns the raw bytes of a price account into a typed record, or says why not. It knows three accounts and two layouts. Everything else is refused. The time comes from the chain's Clock, never from the caller. A source that states no confidence gets `None`, not 0.
- `readiness.py`, `readiness.json`: the table. Results come from the files. The items that nobody has run are written down once, and a test checks that they can only say NOT RUN or UNKNOWN.
- `test_readiness.py`: 7 tests. 28 wrong accounts and readings are refused, a changed file changes the result, and perfect numbers alone do not open the market.

A file hash shows that the bytes are the same. It does not show that a price was right.

## Oracle changes, by pull request

| Merged | Open, in the order they build on each other |
|---|---|
| [#1327](https://github.com/Solizardking/Crust/pull/1327) one-step price refresh, live on the Devnet keeper | [#1347](https://github.com/Solizardking/Crust/pull/1347) → [#1350](https://github.com/Solizardking/Crust/pull/1350) → [#1354](https://github.com/Solizardking/Crust/pull/1354): the keeper's fee journal. Not deployed |
| [#1352](https://github.com/Solizardking/Crust/pull/1352) populated market (M31) | [#1351](https://github.com/Solizardking/Crust/pull/1351) → [#1355](https://github.com/Solizardking/Crust/pull/1355) → [#1385](https://github.com/Solizardking/Crust/pull/1385) → this one: two sources, passports, strict reader |
| [#1361](https://github.com/Solizardking/Crust/pull/1361) reduce-only rule for stale markets, local only | [#1389](https://github.com/Solizardking/Crust/pull/1389) percolator-lean's adapter, [#1360](https://github.com/Solizardking/Crust/pull/1360) ARM64 replay of M24 and M25, [#1333](https://github.com/Solizardking/Crust/pull/1333) the frozen dossier |

[#1341](https://github.com/Solizardking/Crust/pull/1341) is an earlier version of what [#1347](https://github.com/Solizardking/Crust/pull/1347) does.
