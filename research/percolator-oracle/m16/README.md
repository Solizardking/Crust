# M16 · A made-up price record that checks its input

The earlier compiled records (M1 and M3) accept any number from anyone. This one checks five things before it stores
a value: who wrote it, which feed it is for, its scale, its age and its uncertainty.

**Every value here is made up.** The program reads no real feed and is not fit for a market or mainnet.

| Check in `observe` | What it means |
| --- | --- |
| Publisher | The one key that opened the feed must sign |
| Clock | The one clock account chosen at the start |
| Feed ID and decimals | Must equal the feed's own |
| Time | Newer than the last value, not in the future, and at most `max_age` old |
| Price and confidence | Above zero, and confidence at most `max_confidence_bps` of the price |
| Step | At most `max_step` away from the last price |

`check_fresh` succeeds only while the stored value is still fresh. A reader would put it in its own transaction.
After opening, only the publisher can change a value, and nobody can change the settings.

## Results (author's run, Linux x86-64)

- **Proof:** all 27 rules hold for every input, on the compiled 4,528 bytes, with Z3 5.5.0.
- **Removed checks:** each of the 15 checks in `observe` and `check_fresh` was removed on its own. Without 13 of them the
  program is no longer proved. The other two refuse a time in the future: without them, the subtraction that follows still
  stops the program, with a less clear error.
- **Local run:** 600 steps in LiteSVM 0.29.0. 225 succeeded and 375 were refused, each with the expected error code, and the
  record matched a separate Python model after every step.

```bash
export PYTHONPATH=.
python3 research/percolator-oracle/m16/prove.py
python3 research/percolator-oracle/m16/replay.py
python3 -m unittest discover -s research/percolator-oracle/m16
```

## What this does not show

- **That a price is true.** The publisher is only a key. Whoever holds it can sign a wrong price.
- **That the time is true.** Crust programs cannot read Solana's clock. A named keeper moves this one. If the keeper
  stops, old values keep looking fresh.
- **Anything about Pyth.** No provider signature is checked. Crust can read another program's account only if it has an
  8-letter tag and `u64` or `key` fields. The archived Pyth account in M12 has a binary tag, one-byte and signed fields.
- **Anything about Percolator.** No Percolator program is called or compared.
- Nobody independent has reviewed it. Agave has not run it.

## Before a real feed

1. Crust needs to read Solana's clock.
2. Crust needs to read accounts with a binary tag and other field sizes, so that it can check a provider's own account.
3. The provider must confirm access and permitted use, and an independent reviewer must check the result.
