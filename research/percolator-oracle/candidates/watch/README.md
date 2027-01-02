# A price watch that can stop and go on

Two readings of 24 hours were lost when our machine restarted ([what happened](../day/README.md)). `watch.py` is the next version of that reader. **No real price was read for this folder.** It was
tried on SYNTHETIC prices only, and it has no result about any provider.

**Do not use it for the run that is going on** on the owner's Mac. That one keeps its plan and its tool, `../day/day.py`, until January 2, 19:07:56 UTC. Nothing in that folder was changed.

## What is new

| | `day.py` | `watch.py` |
|---|---|---|
| Goes on after a stop | yes | yes |
| A line that was cut off by the stop | the next read lands on the same line and is lost too. It counts as a miss | stays there, and the next read gets its own line |
| Shows that a log was not changed later | no | **marks**: one at each start and one after every 60 reads, with the SHA-256 of everything above |
| Two watches on one file | possible | refused |
| A report before the end | the missing rest counts as not fresh | counts only the reads that were due, and says **NOT COMPLETE** |
| Reasons | how many of each error | and each stretch that was missed, with why |

A mark proves something only to somebody who has it from before. So send the newest mark to another place now and then. Whoever owns the machine can otherwise write a whole new log.

The reads themselves have the same form, and `day.py receipt` reads a log of this tool. One number is different on purpose: `day.py` compares two prices even when one is too old, and here only two
fresh ones are compared.

## The report, for a dashboard

[`report.schema.json`](report.schema.json) says what each field means. The important ones:

- **Every planned read is in exactly one of eight states.** Together they are `planned`. A read that our own watch missed counts against the result, like every other miss.
- **Percentages are of `due`**, the reads whose time had come. A page shows `due` next to them, and `NOT COMPLETE` until `complete` is true.
- **`gaps`** is every stretch without two fresh prices that agree, with its reasons and its length.
- **How far apart and how sure** is given for the reads that had such a value, with their number. Chainlink states no confidence, so there it says that, and not zero.
- **What an account said is not a delivery.** The report lists what it does not show: that the server told the truth, that a provider signed, that the block was final, that a program got the price in time.
- `market_may_open` is always false. The limits are the old ones, and a test holds them there: 30 seconds, two sources, at most 0.50% apart.

No page of ours reads this report yet.

## The providers, as data

[`providers.json`](providers.json) holds [PROVIDERS.md](../PROVIDERS.md) with a source for each statement: measured here, or seen in a search and never opened. **For none of the five did I find a
documented promise of availability.** There is still no recommendation. It waits for the full 24 hours, a review, and written answers about rights.

## What was tried

Four SYNTHETIC hours, 960 reads, with two stops, four errors, a source that stands still and prices that are too far apart. The report is always the same, byte for byte:
`synthetic-report.json`, SHA-256 `8e38f38cafaf3d87ae80208b63804d879f4c47d8be2072fe8c7436a77821f3a7`.

| | |
|---|---|
| Tests | 12 of 12, in two seconds |
| One bit changed above the last mark | noticed 60 of 60 times. So were a line taken out, doubled, or moved |
| Stopped after any byte, and started again | 64 places tried. What was written before is still there |
| Against a real server, on a Mac, for 24 hours, by another person | **NOT RUN** |

```bash
python -m unittest test_watch
python synthetic.py && git diff --exit-code synthetic-report.json
```

The second line also writes `synthetic.log`, which is not in the repository. A market for real money stays **NO-GO**.
