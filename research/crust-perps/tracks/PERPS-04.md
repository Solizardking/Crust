# PERPS-04 — Host performance

**Status: proposed candidate — not funded/activated, owner approval required.**

**Proposed budget (proposal only):** 0.25 SOL only after owner approval. No
budget commitment yet. This document does not add a ledger slot.

## Goal

Measure parsing, arithmetic and serialization of the identical local synthetic
workload, with compile timing reported separately from replay timing. Results
are host observations, not a ranking and not a Solana CU claim.

## Starting files

- [`bench.py`](../bench.py)
- [`fixtures/synthetic_tape.json`](../fixtures/synthetic_tape.json)

## Acceptance criteria

- [ ] The same tape is used for parse, arithmetic, replay and serialize timings.
- [ ] Compile/load time is reported separately from replay time.
- [ ] The harness never opens a network connection or calls a public trading endpoint.
- [ ] The report includes iteration count, toolchain versions, and a statement of limits.
- [ ] Correctness still holds: the replayed book matches the pinned synthetic result.
- [ ] Replay commands, hashes, DCO and AI disclosure.

## Replay

```sh
python3 research/crust-perps/bench.py --smoke
python3 research/crust-perps/replay.py
```

## Out of scope

Mainnet CU, public RPC, live routers, and any comparison that implies a
live venue ranking.

## Claims

If this track is later activated, claims go only through
https://crust.trade/claim and https://bounty.crust.trade under the original
terms. No DMs. One active slot per account.
