# IMP-02 · Fictional ticket normalization

[Activated contributor @arin30](https://github.com/Solizardking/Crust/issues/765#issuecomment-8129722861) · Apache-2.0

This independent offline exercise uses invented records. It makes no claim of Imperial affiliation or live wire compatibility.

## ticket/v1 schema

Each cases.json entry contains a label, an input object and the expected tuple. A null expectation means rejection. Only the three keys below are allowed.

| Key | Input | Result |
| --- | --- | --- |
| amount | Required USD string, up to six fractional digits | usd_micro |
| quote | Required USD string, up to nine fractional digits | usd_nano |
| fee_bps | Optional null or integer from 0 through 100 | fee_bps |

Canonical text uses ASCII digits, a single zero or a nonzero leading digit, and an optional decimal point followed by digits ending in a nonzero digit. Signs, exponents, whitespace, rounding and redundant zeros are forbidden. Every scaled value must fit an unsigned 64-bit integer. The fee cap is specific to this fixture.

The result is [usd_micro, usd_nano, state, fee_bps, charge_micro]. Absent and explicit null produce states 0 and 1 respectively with two null outputs. State 2 preserves zero as a supplied rate. Charge is the floor of amount in microdollars times fee_bps divided by 10,000. A wide intermediate lets the maximum valid amount pass even when the product exceeds u64.

## Reproduction

Use Python 3.12.16 and Crust compiler source at b5a71ecc8b55a508a8c264df0f42e4fa4f83eec2. From the repository root run

    python3 research/imperial-crust/imp02-parity/replay.py -v

The runner executes these steps in a temporary build directory for generated output. Equivalent standalone commands from the root are

    python3 -m compiler check research/imperial-crust/imp02-parity/record.crust
    python3 -m compiler compile research/imperial-crust/imp02-parity/record.crust --target python --out /tmp/imp02-ticket.py

The host splits decimal strings without floating point. Compiled Crust checks fraction bounds, multiplication, addition, state consistency and fee limits. The independent reference checks text character by character and uses Decimal scaling and Python integer division. Both paths are checked against explicit fixture expectations.

| Check | Result |
| --- | --- |
| Crust check and compile to Python | Pass |
| Six valid tuples and eleven rejected records, including four overflow traps | Pass |
| Sixteen invalid representations applied to each USD field | Pass (32) |
| Direct invalid components and impossible fee states | Pass (5) |
| Failed cases | 0 |
| Full repository suite, other backends, live services | Not run |

The replay starts with decoded JSON objects. It does not detect duplicate keys in raw JSON or establish correctness beyond the tested inputs. No external data or third-party code was added.

## SHA-256

    record.crust c398015d30d1c6a1e6857b78a21358fa5fcea4682beab2bf93a8c676e924807b
    cases.json a317b8e130b3321519e412118c4527035ddd4e1ff0bd4b07dd3cba87ce3f594d
    replay.py 6064dd5bad9fd31a4e720c5acacc0e71e462a38510b0735d9b39f5732fe0cb77
    compiled.py 37a07700d2f72b1fe6ebf18799c44ec5c60d15d67e4a812cf78b0f4d51e666ec

OpenAI Codex drafted the plan, implemented the conversions and reference, ran the tests and checked the results. No separate manual verification by the contributor is claimed.
