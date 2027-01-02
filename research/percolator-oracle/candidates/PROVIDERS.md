# Which second price source? A decision for the owner

**Recommendation: buy nothing yet. Ask Pyth and Switchboard the questions below, then try both for 24 hours, reading only.** They are the only two for which I found a published price and a speed that could fit under 30 seconds. Today's free accounts cannot do it: both were fresh together in 23 of 240 readings of [the first hour](README.md).

Looked up on January 1, 2027. Most of these pages could not be opened from here, so I read only what a search showed of them. **"Unknown" means that I did not find it. Check every line on the linked page before you pay.**

| | Pyth | Chainlink | Switchboard | RedStone | Stork |
|---|---|---|---|---|---|
| Free to read on chain today | yes, [one account](README.md) | yes, [one account](README.md) | unknown | unknown, no account found | unknown |
| How fresh that was here | 132 of 240 | 36 of 240 | not measured | not measured | not measured |
| Faster way | fetch signed prices yourself. Since August 26, 2026, this needs a key ([docs](https://docs.pyth.network/price-feeds/core/upgrade)) | Data Streams | Surge | pull, or push | pull. The user of the price sends it in ([crate](https://docs.rs/stork-solana-sdk)) |
| Stated speed | 1 second in the cheapest plan ([post](https://www.pyth.network/blog/the-pyth-core-upgrade)) | unknown | every 10 seconds in the free plan, 450 ms in Pro ([docs, its page for Sui](https://docs.switchboard.xyz/docs-by-chain/sui/surge)) | unknown for Solana | unknown |
| Price | from $500 a month with 1-second crypto prices, from $2,500 for Pro ([list](https://www.pyth.network/pricing)) | subscription, price unknown | 2 feeds free, Pro about $3,000 a month, paid in their token ([guide](https://docs.switchboard.xyz/ai-agents-llms/surge-subscription-guide)) | unknown | unknown |
| Right to use | $500 plan: may be displayed, **may not be passed on**. Pro: limited ([list](https://www.pyth.network/pricing)) | unknown | unknown | unknown | unknown |
| Can a program on Solana check who signed | yes ([docs](https://docs.pyth.network/price-feeds/pro/integrate-as-consumer/svm)) | yes ([docs](https://docs.chain.link/data-streams/tutorials/solana-onchain-report-verification)) | yes ([crate](https://docs.rs/switchboard-on-demand)) | unknown | yes, by its name ([crate](https://docs.rs/stork-solana-sdk)) |
| How sure it is | a confidence width | a bid and an ask at a set depth ([docs](https://docs.chain.link/data-streams/reference/report-schema-v3)). Not the same as a confidence | unknown | unknown | unknown |
| A promise of availability | unknown | unknown | unknown | unknown | unknown |
| Work for us | small: our program reads their signed price account already | medium: new record and check | medium: new record and check | not estimated | not estimated |

## Two things that could stop each of them

- **Pyth:** a market on chain shows the price to everybody. Is that "passing on"? If it is, the $500 plan does not fit. Ask in writing.
- **Switchboard:** a feed there is put together from other sources. If one of them is Pyth, then Pyth and Switchboard are not two sources. The free plan also needs a transaction that the owner signs.

## Questions to send, not sent by us

1. May a public trading program on Solana store and show your SOL/USD price? In which plan?
2. What is the longest time without a new price in the last 90 days, and is there a promise?
3. Which sources go into SOL/USD?
4. What exactly does the width, or the bid and ask, mean?
5. What does it cost in a month with one market, and with ten?
6. What happens to us when a payment or your service stops?

## The decision

| Step | State |
|---|---|
| One hour, two free accounts, one server | done |
| [24 hours](day/README.md), the same two accounts, one server | not finished: our machine restarted. **Running again on the owner's Mac until January 2, 19:07:56 UTC**, with its own plan |
| 24 hours from a [second server](day/plan-second.json) | not finished, for the same reason |
| Written answers about rights | the owner |
| A key, or a subscription | the owner, after the answers |
| 24 hours with the new source, reading only | after that |
| A market for real money | **NO-GO** |

What does not change for any provider: 30 seconds, two sources, at most 0.50% apart, and shut when one is missing.
