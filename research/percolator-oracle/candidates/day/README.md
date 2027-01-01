# 24 hours of public prices: planned, not finished

**There is no result.** Both plans were published before their first read. Both readings stopped on January 1 when our machine restarted, some time between 16:52 and 18:47 UTC, and the files with the reads were lost with it. They held about 210 and 90 of the 5,760 planned reads. We give no numbers from them, because nobody could check them.

The old plans stay as they are. We do not start a new day on that machine, because it goes to sleep when nobody works on it. To run it, use a computer that stays on:

1. Copy `plan.json`, set `begins_unix` and `begins` to a time in the future, and publish it.
2. Start `day.py run`, and keep a copy of `rows.jsonl` somewhere else every hour.

## The plans

- From January 1, 2027, 16:00 UTC, for 24 hours: one read every 15 seconds, 5,760 in all.
- The same two SOL/USD accounts as in the [first hour](../README.md), Pyth and Chainlink on Solana's mainnet, from Solana's public server. No key, and nothing is sent.
- A price counts as fresh up to 30 seconds. A read without an answer, or one that was not made because our machine stopped, counts as **not fresh**. By this rule the first try failed. Nothing is filled in and nothing is left out.
- `day.py` can be stopped and started. It goes on with the next planned read and never makes up for an old one.

**A second server.** The plan [`plan-second.json`](plan-second.json) asks the public server of PublicNode for the same two accounts, as often and as long, but from 16:30 UTC. It too was published before its first read. Two servers that say the same are still two servers, not a proof.

**Our own traffic.** Between 16:28 and 16:35 UTC on January 1 we asked both servers for large blocks, from the same machine, for another comparison. In that time each server refused one planned read (number 130 and number 7, error 429). Both count as misses, like any other. We stopped the other comparison.

Whatever the numbers are, a market for real money stays shut: one server's word is not proof, and the signatures of the providers are not checked here.

```bash
python -m unittest test_day
python day.py run plan.json rows.jsonl
python day.py receipt plan.json rows.jsonl
```
