# Price sources for a real market: one hour of reading, and who could sell us a faster price

**Result: the two public price accounts are still too slow. Both were fresh together in 23 of 240 readings. The mainnet market stays shut, and the 30-second limit stays as it is.**

This adds one hour of public readings and a list of providers to the [table of what is ready](../readiness/README.md). It changes no rule, no keeper and no market.

## One hour, every 15 seconds

Read from Solana's public mainnet server on January 1, 2027, from 14:21 to 15:21 UTC. 240 reads were planned before the first one, and 238 were answered. The server turned two away for asking too often. They count as not fresh.

| | Pyth SOL/USD | Chainlink SOL/USD |
|---|---:|---:|
| Price at most 30 seconds old | 132 of 240 | 36 of 240 |
| Half of the readings were at most this old | 28 s | 91 s |
| Oldest | 55 s | 181 s |
| Says how sure it is | yes, at worst 0.07% | no |

- At least one of them was fresh in 145 of 240 readings, both in 23 of 240.
- They never differed by more than our limit of 0.50%. The most was 39.9 hundredths of a percent. Part of that is age: the older price is simply from another moment.
- For almost six minutes in a row there was no moment with two fresh prices.

`reading.json` has every answer with the raw bytes of the accounts. SHA-256 `2d0b4a1cedb6a55f4b5a15b150dcad4881e0bbcae32081150fc0837a4f87b3af`.

```bash
cd research/percolator-oracle/candidates
python observe.py receipt reading.json | cmp - receipt.json
python -m unittest test_observe
```

A new hour: `python observe.py record --minutes 60 --every 15 --output NEW.json`. It only reads, and needs no key.

**What this does not show.** One server told us the bytes, and nobody checked that they are in a finalized block. We did not check any provider's signatures. One hour on a holiday is not 24 hours. A hash shows that the recording is unchanged, not that a price was right.

## Providers

We have bought nothing, asked nobody and hold no key. [PROVIDERS.md](PROVIDERS.md) compares Pyth, Chainlink, Switchboard, RedStone and Stork by speed, price and the right to use them, says what I did not find, and lists the questions to ask.

## What would have to be true before the gate opens

| Needed | Now |
|---|---|
| Two sources fresh in every reading for 24 hours, gaps counted | 23 of 240 in one hour |
| Signatures checked in our own run | not run |
| A second server with the same answer | not run |
| The account shown to be in a finalized block | not run |
| A written right to use the prices | unknown |
| A review by somebody outside | not run |

A fast price alone opens nothing. `market_would_be_open` is always false in this receipt, and a test checks that perfect numbers do not change it.

## For the owner: if a source is chosen

Nothing here runs by itself. Each step needs its own yes.

1. Ask the questions above and get the answers in writing. Decide on a monthly limit.
2. Save the key as a network secret for that one host. Never in a file, a log or a chat.
3. Repeat the hour above with the new source, reading only. Stop if fewer than all planned readings are fresh, or if two sources differ by more than 0.50%.
4. Repeat it for 24 hours, with a second server.
5. Only then a test on Devnet, with the keeper's limit of 0.4 test SOL a day as it is. Stop if it pauses for longer than today's keeper does.
6. Going back means: the market keeps today's Chainlink feed, and the key is deleted at the provider.
