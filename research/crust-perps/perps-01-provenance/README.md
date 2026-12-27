# PERPS-01 — Record schema and provenance: parser/schema alignment

Refs #759 — activated for @Mamco1ntrg on 2026-12-26
(https://github.com/Solizardking/Crust/issues/759#issuecomment-8098918233).
Mutually exclusive BUILD-01..10 queue requests (#725–#734) were withdrawn
the same day per the one-active-slot rule. Offline and fictional only:
synthetic tapes, no network, keys, signing, trading, deployment, or live
data. Acceptance is not payment; claims only via https://crust.trade/claim
under the published terms.

## Problem

The published schemas were stricter than the parser that is supposed to
enforce them, and some out-of-domain tapes crashed instead of failing with
a structured receipt (probed on the pinned base before changing anything):

- `market_id` values violating `^FICT:[A-Z0-9-]{1,32}$` were accepted:
  `FICT:lower`, `FICT:` (empty suffix), and a 100-character suffix all
  replayed `ok: true`.
- Negative or above-u64 integers escaped `parse_tape` and crashed:
  `initial.long_cash = -5` and `lots = -1` raised `ValueError` from the
  integer reference; `initial.long_cash = 2**70` trapped in the Crust
  interpreter. No structured failure was produced.
- Duplicate JSON keys were silently last-wins, and `NaN`/`Infinity`
  constants were accepted by the bounded loader.
- `receipt.schema.json` left `final`, `failures`, `market_id`, and
  `artifact.tape_sha256` effectively unconstrained, and
  `replay.schema.json` gave the initial book no upper bound.

## Solution

- `replay.py`: `market_id` must full-match the schema pattern; every
  numeric tape/event/initial field must be an integer inside the u64
  domain (`require_u64`), so out-of-domain values return
  `parse_rejected` receipts instead of crashing. In-u64 but
  out-of-schema values keep their existing engine codes (`seq_zero`,
  `timestamp_bound`, `price_rejected`, ...), so shipped negative fixtures
  and the PERPS-03 verifier are unaffected. The bounded loader rejects
  duplicate keys and non-finite constants.
- `schemas/replay.schema.json`: initial book fields gain the u64 maximum.
- `schemas/receipt.schema.json`: `market_id` pattern, `events_applied`
  ≤ 64, typed `final` book, typed `failures` items, and a hex-64 pattern
  for `artifact.tape_sha256`. Receipt shape itself is unchanged: schema
  id, `source` hashes, `model` label, and `artifact` hash stay distinct
  label groups, and the five disclaimer flags stay `const: false`.
- `test_perps.py`: four PERPS-01 regression tests (market-id pattern,
  out-of-u64 structured rejection, duplicate/non-finite JSON, distinct
  provenance labels).
- `verify_schema.py` in this directory: 25 offline checks, machine
  record in `results.json`.

## Measured results (2026-12-27, Python 3.12.3)

- Verifier: **25/25 checks passed**, exit 0.
- Positive replay unchanged: SHA-256
  `3a5dec4be88ba9db31da6eeb7577084035751d192aa5d2c0c20abc52e0ec6e6e`,
  `ok: true`, 3 events, final `4996 / 5001 / 3`.
- Negative bundle unchanged: SHA-256
  `cd850b4b22a7ceb865aa923dceb5dd21b67308eedebc816763d210a9d75b32fc`,
  codes `unknown_kind`, `seq_gap`, `timestamp_order`, `price_rejected`,
  `insufficient_cash`, `event_bound`.
- `sh research/crust-perps/check.sh`: passed (12 tests, OK).
- PERPS-03 verifier still passes 21/21 against the tightened parser.

## Honest limits

- Oversize input files (>65,536 bytes) are still rejected pre-parse with
  a stderr message and nonzero exit, not a structured receipt — unchanged
  from the base, recorded as observed.
- This tightens the offline Python parser and JSON schemas only; no
  compiled sBPF, LiteSVM, or Lean proof was run for this track, and a
  matching receipt hash shows repeatability, not deployed-code correctness.

## Reproduce

```sh
python3 research/crust-perps/replay.py
python3 research/crust-perps/replay.py --negative
python3 research/crust-perps/test_perps.py
python3 research/crust-perps/perps-01-provenance/verify_schema.py
sh research/crust-perps/check.sh
```

AI-assisted (Muse): code and tests were AI-drafted and then executed
and checked locally with the commands above; every claimed result is from
those runs.
