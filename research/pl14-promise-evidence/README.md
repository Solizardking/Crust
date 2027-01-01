# PL-14: Promise/evidence taxonomy with a fictional bounded-integer example

Documentation-only delivery for [PL-14 (#933)](https://github.com/Solizardking/Crust/issues/933),
activated for @GalleylaCryptoCurrancy on 2026-12-28 (activation comment
`8158075598`); all work in this folder was produced fresh after that
activation. Sole active assignment; the DEFAI-07 (#820) alternative was
withdrawn the same day (comment `8158181536`). The example is **original and
fictional**: it models no real protocol, and **no deployed-code equivalence
is claimed** anywhere in this delivery.

## The taxonomy

Promise-driven verification claims blur three different scopes —
implementation, property, and proof — so a reader cannot tell what is
established versus merely asserted. Every promise should carry its evidence
level, and a claim is only as strong as the level actually produced:

| Level | Name | What it establishes | What it does not establish |
|---:|---|---|---|
| 0 | Assertion | Someone states the claim | Anything about code or behaviour |
| 1 | Implementation evidence | Pinned code exists and can be read at an exact revision | That the code behaves as claimed |
| 2 | Property evidence | The stated property held over a stated, reproducible domain (tests / exhaustive bounded check / replay) | Behaviour outside that domain; absence of counterexamples elsewhere |
| 3 | Proof evidence | A machine-checked proof of the property over a stated model | That the model matches compiled/deployed artifacts |
| 4 | Deployed equivalence | The proven model is tied to a pinned deployed artifact | Future deployments or changed artifacts |

Rule: **claimed level must not exceed evidence level.** An overstated claim
is not "mostly true" — it is unsupported, and must be labeled as such.

## The fictional example

`bounded_ledger.crust` is a synthetic bounded counter: a fictional ledger
holds `total` units under a hard `cap`; `within_cap` is the guard,
`add_bounded` is only meaningful under the guard, and `remaining` reports
headroom. It is written in the same plain function style as
`examples/checked-u64/margin.crust`. No live protocol interaction,
deployment, signing, accounts, keys, or transactions are involved.

## Promise table (checked by `checker.py`)

Two independent ordinary reference routes must agree exactly — Route A, a
direct transcription of the `.crust` functions, and Route B, an independent
headroom formulation (unit-increment addition, count-up remaining) sharing
no code path with Route A. Supported promises are checked exhaustively over
cap 0..16 × total 0..20 × delta 0..20 (7,497 cases) plus boundary cases at
cap = 1000.

**Scope clarification (maintainer review, 2026-12-28):** the per-promise
counts in the table below (968 / 3,213 / 2,224) count only cases inside the
exhaustive small domain above; they **exclude** the six extra cap = 1000
boundary cases, which are checked separately and are not included in those
counts. The checker executes the two Python **reference models** (Routes A
and B); it does **not** compile or execute the `bounded_ledger.crust`
artifact itself, so this delivery provides no evidence about the `.crust`
artifact's compiled behaviour — that remains an unsupported claim (PL14-P6).

| ID | Promise | Scope | Claimed | Evidence | Verdict |
|---|---|---|---:|---:|---|
| PL14-P1 | `add_bounded(total, delta) <= cap` whenever `within_cap(total, delta, cap)` | Fictional example, exhaustive small domain only (968 guarded cases; cap=1000 boundaries excluded from count) | 2 | 2 | **Supported** |
| PL14-P2 | `remaining(cap, total) + total == cap` whenever `total <= cap` | Same exhaustive small domain only (3,213 cases; boundaries excluded) | 2 | 2 | **Supported** |
| PL14-P3 | `within_cap` is false when `delta` exceeds headroom `cap - total` | Same exhaustive small domain only, negative direction (2,224 cases; boundaries excluded) | 2 | 2 | **Supported** |
| PL14-P4 | Safe for all u64 inputs, including trap/overflow semantics | All u64 | 3 | 2 | **Unsupported** — no proof produced; bounded domain only |
| PL14-P5 | Equivalent to a deployed protocol or deployed code | Deployed systems | 4 | 0 | **Unsupported** — fictional example, nothing deployed |
| PL14-P6 | Overflow impossible in compiled bytes | Compiled artifact | 3 | 1 | **Unsupported** — source pinned, no compiled artifact examined |

Negative controls, all refused/detected by the checker: an out-of-bound
delta at a full cap (`total=1000, delta=1, cap=1000`), a zero cap, and the
three overstated claims PL14-P4/P5/P6, which the taxonomy gate labels
unsupported rather than passing silently.

## Reproduce

```sh
cd research/pl14-promise-evidence
python3 checker.py   # writes results.json, prints PASS line
```

Two consecutive runs are byte-identical (`logs/run1.log`, `logs/run2.log`;
`results.json` unchanged across runs). SHA-256 at submission:
`bounded_ledger.crust 694bad01b4dc09d3002aa17d429a6d7ed5fb80c15177d7dee14f2c6757e27c8c`,
`checker.py 4547fbe3fcb78d4dcff197a4e16ee767a7b0c260e4f09e2a4f87e278de8e38e7`,
`results.json 1a7c551a7280683206a17e6e4bc27b4d574b6f60faeef2125a255bcb29d9d985`.

## Pins and provenance

- Crust base at activation: `Solizardking/Crust` main
  `47bde004555823c5586797951e320d6e1816855e`.
- Reference: assurance wave, PR #930; slot terms in issue #933.
- Activation: issue #933 comment `8158075598` (2026-12-28); acknowledgement
  `8158177400` and DEFAI-07 withdrawal `8158181536` same day.
- Example and checker are original to this delivery; no third-party code.

## Disclosure, license, limitations

- **AI disclosure:** this delivery was produced with AI assistance under
  human direction; it is not a Crust Bot run. Claims were verified by
  execution (two independent routes + negative controls), not by assertion.
- **License:** contributed under the repository's terms with DCO sign-off
  on the commit.
- **Limitations:** documentary only. Level-2 evidence over a bounded domain
  is not a proof (level 3) and says nothing about compiled bytes, trap
  semantics, or any deployed system (levels 3–4 explicitly unsupported
  above). No live target testing, accounts, keys, transactions, signing,
  broadcasting, or deployments were involved. Independent review required
  before merge, per the slot terms.
