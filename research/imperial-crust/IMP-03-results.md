# IMP-03 • Fictional fee and funding display

For [issue #766](https://github.com/Solizardking/Crust/issues/766), activated
for `eliviafiaa-ai`, based on upstream main
`b1708207fa6317869c295c56e04ddb57e74175e1`. Fictional records only,  <!-- pragma: allowlist secret -->
paper-only, offline. No Imperial affiliation, no live API calls, no live
trade quotes, no leverage optimization, no wallets, keys, signing or funds.

## Model

Units: money is integer micro-USD (1 USD = 1,000,000 micro); a fee rate is
integer basis points (1 bp = 1/10000); a funding rate is integer `rate_e9`  <!-- pragma: allowlist secret -->
per hour (0.001%/hour = 10000 `rate_e9`, since 0.001% = 0.00001 and  <!-- pragma: allowlist secret -->
0.00001 × 1,000,000,000 = 10000).  <!-- pragma: allowlist secret -->

- **Floor fee:** `fee_micro = floor(notional_micro × fee_bps / 10000)`,  <!-- pragma: allowlist secret -->
  with `fee_bps ≤ 100` (builder fee likewise floored, `builder_bps ≤ 10`).
  Flooring never rounds up: a 1-micro notional at 1 bp fees 0 micro, and
  15.000001 USD at 1 bp fees exactly 1500 micro (the 0.0001-micro fraction  <!-- pragma: allowlist secret -->
  is discarded, not carried).
- **Two-step funding:** first
  `hourly = floor(notional_micro × rate_e9 / 1,000,000,000)`, then
  `amount = floor(hourly × seconds / 3600)`. The intermediate floor is part  <!-- pragma: allowlist secret -->
  of the model, so the two-step amount is never above the single-step exact
  amount and can be strictly below it (see divergence below).
- **Display reconciliation:** `cents = floor(micro / 10000)`,  <!-- pragma: allowlist secret -->
  `remainder = micro − cents × 10000`, with `remainder < 10000` enforced;  <!-- pragma: allowlist secret -->
  `cents × 10000 + remainder` reconstructs the integer micro amount exactly,  <!-- pragma: allowlist secret -->
  including 0, 1, 9999, 10000, 10001 and the largest u64 value.  <!-- pragma: allowlist secret -->
- **Missing funding stays unavailable:** an absent or null funding rate or
  hold time yields state `unavailable` with no amount — never a coerced
  zero. A present zero rate is a real present zero.
- **Bounds:** inputs outside u64, negative or non-integer inputs, fee rates
  above the documented bounds, and results above u64 are refused with an
  error rather than wrapped or clamped.

## Worked examples (fictional records only)

| Example | Arithmetic | Result |
| --- | --- | --- |
| Fee | 10,000 USD = 10,000,000,000 micro; floor(10,000,000,000 × 1 / 10000) | 1,000,000 micro = $1 |  <!-- pragma: allowlist secret -->
| Funding | 20,000 USD = 20,000,000,000 micro; hourly = floor(20,000,000,000 × 10000 / 1,000,000,000) = 200,000 micro; floor(200,000 × 86400 / 3600) | 4,800,000 micro = $4.80 |  <!-- pragma: allowlist secret -->
| Funding display | 4,800,000 micro split | 480 cents + 0 micro remainder, reconciles to 4,800,000 |

## Two-step divergence (documented, not a defect)

For a fictional 1,999,999-micro notional at `rate_e9` 10000 held 86400  <!-- pragma: allowlist secret -->
seconds: hourly floors 19.99999 micro to 19 micro, so two-step funding is  <!-- pragma: allowlist secret -->
456 micro, while the single-step exact amount floored once at the end is
479 micro. The 23-micro gap is the cost of the documented intermediate
floor; displays must use the two-step amount, not the exact one.

## Independent reference

`python/imp03_reference.py` is a separate implementation using exact
`fractions.Fraction` arithmetic, floored once per documented step; it does
not import `reference.py`, `subject.py` or any Crust code, so agreement with
the integer model is a cross-check rather than the same formula restated.
`tests/test_imp03.py` covers the worked examples, zero/one-unit/largest-u64
boundaries, overflow and bound refusal, two-step ≤ exact across a grid, the
divergence case, display reconstruction, and absent/null/zero funding.

SHA-256 of the added files as submitted:

- `python/imp03_reference.py`:
  `79ac039602b86c24fb674f06d283632eeef332dbb0c6f6eed80d0bdcdc03b385`  <!-- pragma: allowlist secret -->
- `tests/test_imp03.py`:
  `c43213a8b5e038d8c38fdea6badf5330b798ffb4a2cb542f2efcdd6594b12c3e`  <!-- pragma: allowlist secret -->

## Commands and pass / fail / not-run

Environment: Linux x86_64, Python 3.12.3. From the repository root:

| Command | Result |
| --- | --- |
| `python3 research/imperial-crust/python/imp03_reference.py` | pass (worked fee 1000000, worked funding 4800000, missing funding unavailable) |  <!-- pragma: allowlist secret -->
| `python3 research/imperial-crust/tests/test_imp03.py -v` | pass, 13 tests |
| `python3 research/imperial-crust/python/replay.py` | not-run by contributor |
| `python3 research/imperial-crust/python/replay.py --check` | not-run by contributor |
| `python3 research/imperial-crust/tests/test_imp.py -v` | not-run by contributor |
| Live Imperial API, live quotes, trading, deployment, external review | not-run (out of scope) |

## Limitations

- The model verifies display arithmetic on fictional records; it says
  nothing about any live venue's actual fee schedule, funding interval or
  rounding, and no live data was fetched to compare against.
- Negative funding rates and long/short sign assignment are host-boundary
  concerns in the existing subject model and are not re-derived here; this
  reference models magnitudes only.
- u64 bounds are enforced on inputs and on funding/reconciled results;
  intermediate exact arithmetic is unbounded Python integer math, so this
  does not prove a fixed-width implementation cannot overflow internally.

## Disclosure

AI assistance (Muse, a Meta AI agent) was used to draft the independent
reference, tests and this report, and to run the local commands above; the
contributor reviewed the model against the lane spec and acceptance
criteria before submission. No third-party material was added. Apache-2.0.
