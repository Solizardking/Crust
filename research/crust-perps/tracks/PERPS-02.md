# PERPS-02 — Fictional accounting parity

**Status: proposed candidate — not funded/activated, owner approval required.**

**Proposed budget (proposal only):** 0.25 SOL only after owner approval. No
budget commitment yet. This document does not add a ledger slot.

## Goal

Extend or independently replay the fictional fee and funding accounting so the
Crust model and the integer reference agree on named cases and a bounded sweep.
Remainders stay unallocated. Conservation of the closed fictional book holds.

## Starting files

- [`models/accounting.crust`](../models/accounting.crust)
- [`reference/integer_ref.py`](../reference/integer_ref.py)
- [`parity.py`](../parity.py)
- [`fixtures/accounting_cases.json`](../fixtures/accounting_cases.json)

## Acceptance criteria

- [ ] Checked `u64` arithmetic; overflow and underflow refuse rather than wrap.
- [ ] Fee and funding use stated floor rounding and remainder numerators.
- [ ] Named fixtures match both engines, including rejection codes.
- [ ] A bounded exhaustive or documented sweep reports zero mismatches.
- [ ] The integer reference still does not import Crust.
- [ ] No claim about real positions, margin, liquidation, or venue correctness.
- [ ] Replay commands, versions, hashes, DCO and AI disclosure.

## Replay

```sh
python3 -m compiler check research/crust-perps/models/accounting.crust
python3 research/crust-perps/parity.py
```

## Out of scope

Live markets, oracle paths, real funding, orders, and any security or exploit work.

## Claims

If this track is later activated, claims go only through
https://crust.trade/claim and https://bounty.crust.trade under the original
terms. No DMs. One active slot per account.
