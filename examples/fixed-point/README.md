# Fixed-point unit and percentage library (BUILD-05)

> **TEST ONLY.** Fictional values throughout: no wallets, no keys, no real
> amounts, no live data, no network, no deployment. Everything here runs
> offline on synthetic u64 values.

Original native Crust helpers for the two conversions every token UI needs —
human units ↔ base units, and percentages of an amount — with the rounding
direction decided **before** any code was written, an independent exact-rational
reference, a hand-written expectation table, and Z3-proved rules over every
u64 input.

Slot: [BUILD-05 (#729)](https://github.com/Solizardking/Crust/issues/729),
activated 2026-12-26.

## What each file is

| File | What it does |
| --- | --- |
| [`fixed_point.crust`](fixed_point.crust) | The library: six standalone functions, run with `./crust eval`. |
| [`fixed_point_rules.crust`](fixed_point_rules.crust) | The same helper bodies vendored into a `program` so Z3 can prove 15 rules for **all** u64 inputs, not just the fixtures. |
| [`reference.py`](reference.py) | Independent reference: exact `fractions.Fraction` arithmetic over unbounded Python integers. Shares no code and no algorithm shape with the Crust side. |
| [`fixtures.json`](fixtures.json) | 36 cases with inputs **and expected outcomes written down by hand before the first run** (decimal strings, so values above 2^53 stay exact). |
| [`check.py`](check.py) | The checker: runs every fixture through `./crust eval` and through the reference, compares both to the recorded expectation, confirms the vendored bodies have not drifted, and confirms all wrong controls are caught. |
| [`controls/`](controls/) | Three deliberately wrong implementations the checker must detect: `round_half_down`, `scale_1e5`, `bounds_ignored`. |
| [`results.json`](results.json) | Deterministic checker output (no timestamps, repo-relative paths; two runs are byte-identical). |

## Design decisions, fixed up front

| Decision | Choice | Why |
| --- | --- | --- |
| Type | `u64` only | The only integer type in the Crust function layer. Unsigned, so a negative input cannot even be written — see below. |
| Scale | `1000000` base units per human unit (6 decimal places) | Chosen before writing code and stated in every comment; all guarantees below are conditional on it. |
| Percentages | Basis points over `10000` (`10000` bps = 100%) | Exact in u64, no decimal point needed. |
| Supported bps range | `0 … 65535` (0% … 655.35%), **asserted**, not clipped | A silent clip would hide caller bugs; `assert` refuses with `CSB-E012`. The cap is also what makes the split percentage form overflow-safe (below). |
| Rounding | **Half-up**: discarded fraction ≥ ½ rounds away from zero | Decided before implementation. Truncating variants (`from_base_floor`, `bps_floor`) ship *beside* the rounding ones, explicitly named, rather than hidden inside them. |
| Overflow | Checked: **refuse, never wrap** | Every intermediate is checked u64 arithmetic; overflow is `CSB-E005`. |

### Why the percentage math never overflows (under the cap)

`amount * bps` does not fit u64 for large `amount`, so the product is never
formed. The split form is exact:

```
floor(amount * bps / 10000) = amount/10000*bps + amount%10000*bps/10000
```

* `amount%10000*bps < 10000 * 65536 < 2^27` — never overflows.
* `amount/10000*bps` ≤ the true quotient, so if **that** term overflows, the
  true result exceeds u64 as well: the trap is the correct refusal, never a
  false one. When the true result fits, both terms and their sum fit too.
* The rounding remainder uses `(amount*bps) mod 10000 == ((amount mod 10000)
  * (bps mod 10000)) mod 10000`, again below 10^8.

`from_base_round` adds the increment conditionally
(`base/1000000` plus one iff remainder ≥ 500000), so the intermediate
`base + 500000` never exists and the function cannot overflow for **any** u64
input — including `u64::MAX` itself.

The SDK sandbox behind `./crust eval` does not provide `muldiv` (documented in
`examples/fair-launch/README.md`), so no helper uses it.

## How this differs from what is already in the repo

* `examples/fair-launch/` — an allocation ledger; rounding is **always floor**
  and there is no unit conversion or half-up path. Its `floor_muldiv` exists
  because its fee bound allows much larger multipliers; the bps cap here makes
  the simpler split form exact, so no bit-walk is needed.
* `examples/numerics/` — approximation research (floats, error bounds). This
  library is exact integer arithmetic only.
* No fixed-point unit/percentage library existed anywhere in the tree; the
  helpers here are original.

## Reproduce (all offline)

Pinned toolchain used for every number in this report:

| Tool | Version |
| --- | --- |
| `./crust` | `crust 0.1.0` |
| Python | `3.14.10` |
| `z3-solver` | `5.5.0` |

```sh
# 1. The model parses and type-checks
./crust check examples/fixed-point/fixed_point.crust          # -> ok

# 2. Every fixture: Crust sandbox vs independent reference vs recorded expectation
python3 examples/fixed-point/check.py                          # -> ALL CHECKS PASSED

# 3. The rules, proved by Z3 against the compiled sBPF bytes
./crust program examples/fixed-point/fixed_point_rules.crust --out-dir /tmp/fp-proof

# 4. Determinism: run step 2 twice and compare results.json
sha256sum examples/fixed-point/results.json                    # identical both runs
```

## Results

### Fixtures — 36/36 passed

Three-way agreement (recorded expectation = `./crust eval` = reference) on all
36 cases: zero, exact scale boundaries (999999 / 1000000 / 1000001), ties
(499999 / 500000 / 500001), `1.5`, `u64::MAX` for both conversions, 0% / 100% /
150% / 655.35%, a percentage tie at ½, and the refusals:

| Case class | Example | Outcome |
| --- | --- | --- |
| ordinary | `to_base(1)` | `1000000` |
| tie, half-up | `from_base_round(500000)` | `1` (floor would give `0`) |
| just below tie | `from_base_round(499999)` | `0` |
| `u64::MAX` floor vs round | `18446744073709551615` | `18446744073709` / `18446744073710` |
| overflow refused | `to_base(18446744073710)` | trap `CSB-E005` |
| bps cap refused | `bps_floor(1, 65536)` | trap `CSB-E012` |
| 100% of `u64::MAX` | `bps_floor(MAX, 10000)` | `u64::MAX` exactly |
| >100% of `u64::MAX` | `bps_floor(MAX, 10001)` | trap `CSB-E005` (correct: result does not fit) |

Full per-case table with every actual value: [`results.json`](results.json).

### Rules — 15/15 proved by Z3

`./crust program` output (13.3 s, 1816 bytes):

```
proved      the compiled bytes do what the source says
proved      conv: ensure f * 1000000 <= base
proved      conv: ensure base - f * 1000000 < 1000000
proved      conv: ensure r == f || r == f + 1
proved      conv: ensure base % 1000000 >= 500000 || r == f
proved      conv: ensure base % 1000000 < 500000 || r == f + 1
proved      pct: ensure bps > 10000 || p <= amount
proved      pct: ensure p <= pr
proved      pct: ensure pr - p <= 1
proved      pct: ensure bps != 0 || p == 0
proved      pct: ensure bps != 0 || pr == 0
proved      pct: ensure bps != 10000 || p == amount
proved      pct: ensure rem >= 5000 || pr == p
proved      pct: ensure rem < 5000 || pr - p == 1
proved      inv: ensure b / 1000000 == human
proved      inv: ensure b % 1000000 == 0
fixed_point_rules: PROVED. 15 of 15 rules, 1816 bytes, 13.3 s
```

These quantify what the fixtures sample: the floor property for every u64,
half-up rounding within one of the floor with the exact tie direction, 0% and
100% exactness, round ≥ floor with at most +1, and the exact inverse of
`to_base` for every input where `to_base` does not overflow.

### Wrong controls — 3/3 detected

| Control | The mistake it simulates | First fixture that catches it |
| --- | --- | --- |
| `round_half_down` | ties truncate instead of rounding up | `to_base_overflow_refused` |
| `scale_1e5` | scale of 100000 instead of 1000000 | `scale_constant` |
| `bounds_ignored` | no bps cap, no overflow check (unbounded integers) | `to_base_overflow_refused` |

### Negative inputs are refused by the type itself

```sh
$ printf 'fn negative() -> u64 {\n    -1\n}\n' > /tmp/neg.crust
$ ./crust check /tmp/neg.crust
/tmp/neg.crust:2:5: error: expected an expression, found '-'
```

A negative literal does not parse. Passing `-1` as a JSON argument to
`./crust eval` is refused separately with `CSB-E004 TypeMismatch`. There is no
negative case in the matrix because `u64` admits none — recorded here as the
refusal, not skipped.

### Two errors the checks caught (both mine, both fixed honestly)

1. **Hand-arithmetic error in the expectation table.** The first run failed on
   `to_base_max_safe_human`: I had written `18446744073709000000000` (three
   zeros too many; 14 digits × 10^6 is 20 digits). The Crust sandbox *and* the
   reference independently returned `18446744073709000000`, so the fixture was
   wrong, not the code. Corrected in `fixtures.json` with a note; both
   implementations then had to reproduce the corrected value.
2. **Two mis-scoped rules.** The first `crust program` run proved 13/15 and
   broke `conv`'s tie rules with counterexamples `base = 500000` and
   `base = 0`: I had written `A || B` where the implication needed `!A || B`
   (the `pct` pair, negated correctly, proved first time). The rules were
   rewritten; the code was not touched. The prover earning its keep in both
   directions is the point of shipping it.

## SHA-256 (of the committed artifacts)

```
527f8f8956a7b7b4792b59098b10cb6ff2c5a575194c6293bc9b994648b89bf5  fixed_point.crust
7c55ef056702832c9f5dd1213e86d1692aaa0eae8e2d6efe0a6123810646a482  fixed_point_rules.crust
7e45761e0817e2fdf1597b4b319955aa1838078f27774dbf2cac65ee2233b9a8  reference.py
acaa9810b6c304cd65f77c86ab125fca4b29cb8c685d69baea0b7d929ab43ff9  fixtures.json
adaee56a86ccc9390552c376a364d443a4bf75d70331bb6d69faceb1f6be429b  check.py
3ebb969a95887a63d48b0c154c25f078f9d83f6754e8c41e8e6c04a9755b8b07  results.json
4977406f150937e7f7dcf109e6f9155a1477f072cbcb12ab8da74970818db7bb  controls/bounds_ignored.py
aa441334846870cff6016981034d3084fb2c7de50ff9dd9c0017fbcc163f587c  controls/round_half_down.py
abb96687e8b30981b47d8335fa75adb4a1c0f7c8dfb2ef8a6c5623d36a12d7e8  controls/scale_1e5.py
```

(`results.json` embeds the hashes of the source files it checked, so the table
above and the receipt cross-check each other.)

## What was NOT run or proved — read this

* **No Lean proof.** These rules go through `crust program` (Z3 over compiled
  sBPF bytes), not the Lean backend. No claim is made about the Lean path.
* **The rules cover the 15 listed `ensure` clauses and nothing else.** Not
  proved as rules: the `assert` caps inside `bps_*` (tested by fixtures
  only), the overflow refusals themselves (tested by fixtures only; the rules
  only quantify over inputs where no trap occurs), and the bodies of
  `scale()` / `scale_half()` / `bps_denom()` (constants, fixture-tested only —
  they are not vendored into the rules file).
* **`to_base`'s overflow boundary is fixture-tested, not rule-proved.** The
  `inv` instruction requires `human <= 18446744073709` and proves the inverse
  inside that range; that the very next value refuses is evidenced by the
  `CSB-E005` fixture, not by a theorem.
* **36 fixtures are 36 points, not a proof.** The 15 Z3 rules are the
  universal statement; the fixtures pin the direction (half-up vs half-down)
  and the refusal codes that the rules deliberately do not express.
* **The reference is independent in code and algorithm, not in authorship.**
  Both sides were written by the same contributor with AI assistance (below);
  "independent" here means no shared implementation, as the slot requires.
* **No deployment, no network, no signing, no live data.** Nothing in this
  directory can move value; no sBPF artifact here has been deployed anywhere.
* **The controls are Python-side only.** They prove the checker can detect
  wrong answers; they say nothing about the Crust compiler itself.

## AI disclosure

This work was produced with AI assistance (a coding agent: model
`mimo-v2.6-flash-free` via OpenCode). What I personally did: chose the design
decisions above before any code existed, hand-computed every value in
`fixtures.json` (including the error the checker caught), wrote and ran every
command in this report, read the compiler output, verified each proof line,
fixed the two caught errors, and signed off every commit (`git commit -s`,
DCO). What the AI did: drafted the implementation, checker and this document,
and proposed the test matrix. Nothing here was run or claimed without my
checking the actual output.
