# Quotient-bounded mul_div: a specialized divider in the shared lowering

Design note and evidence for the fast path added to the general
`muldiv(a, b, d)` lowering in `compiler/sbpf_draft_amm.py` (the
expression engine shared by the `sbpf-draft-amm` and `sbpf-arena-amm`
adapters). Stacked on the AMM Arena candidate (PR #646); benchmark
context in `manifest.json` and `README.md` of this directory.

## The specialization

The general path divides the full 128-bit product with a normalized
two-digit Knuth divider. The Arena profile showed that divider is
roughly half the non-log cost of a swap. The AMM quote,
`muldiv(net, reserve_out, reserve_in + net)`, has a shape the general
path cannot see: its first operand never exceeds its divisor, so the
quotient is bounded by the multiplier (`floor(a*b/d) <= b` whenever
`a <= d`), and the operands sit far inside u64.

The lowering now emits a guarded fast path ahead of the general one.
It is taken only when the **runtime** operands satisfy all of

* `a <= d` — the quotient bound: the general path's overflow reject
  (quotient above u64) is unreachable, since the quotient is at most
  `b`;
* `a < 2^41` and `d < 2^43` — the width bounds below.

Any failed bound falls through to the general path instruction for
instruction, and divisor zero is rejected before either path, so the
fast path is a pure optimization: every input keeps the general
semantics exactly, including the abort contract. This is the same
runtime-check-plus-fallback pattern as the Claim small-divisor path in
`compiler/sbpf_finance_wide.py`, with wider bounds.

## Why the bounds suffice

Write `b = bq*d + br` and split `a = ah*2^20 + al`. Then

```
floor(a*b/d) = a*bq + fh*2^20 + floor(E/d)
fh = floor(ah*br / d),  fm = ah*br mod d,  E = fm*2^20 + al*br
```

(the Claim decomposition of `sbpf_finance_wide`, chunk 2^20 instead
of 2^21). Every intermediate fits u64 under the stated bounds:

* `a*bq <= quotient <= b` (it is a summand of the quotient);
* `ah < 2^21` and `br < 2^43` give `ah*br < 2^64`;
* `fm < 2^43` gives `fm*2^20 < 2^63`, and `al < 2^20` gives
  `al*br < 2^63`, so `E < 2^64`;
* `fh*2^20` is a summand of the quotient.

The path costs three u64 divisions and two moduli. The compiler
module carries the same proof sketch at the emission site
(`BOUNDED_A_BITS`, `BOUNDED_D_BITS`, `BOUNDED_CHUNK` in
`compiler/sbpf_draft_amm.py`).

## Correctness evidence

`tests/test_muldiv_bounded.py`:

* the decomposition identity is checked against exact floor division
  on a boundary grid, structured edges (a = 0, a = d, b = u64 max,
  both bounds at their maxima, corpus-shaped triples) and 60,000
  randomized in-bounds inputs, asserting every intermediate fits u64
  and the quotient never exceeds `b`;
* both compiled images — specialization on, and off via the
  documented `BOUNDED_MULDIV` knob — run the frozen Arena corpus
  (105 calls), the 19 boundary fixtures and crafted swaps straddling
  each precondition edge (net just below/above 2^41, divisor just
  below/at/above 2^43, `a == d` via a zero-reserve pool, a u64-max
  multiplier) in LiteSVM and agree on success, error code, log
  numbers and post-state everywhere, and with the independent oracle;
* the same differential runs over the draft-AMM image on ~770
  boundary and randomized swaps against `native/draft_amm_reference`;
* with the specialization off, the Arena image is byte-identical to
  the pre-specialization candidate (5,424 bytes, SHA-256
  `052fec90400b4fe0…`), so the general path is untouched.

The Arena oracle gate stays green: corpus 105/105, fixtures 19/19.

## Measurements (local VM label — read the scope)

Runtime: **LiteSVM as bundled with solders 0.29.0, mainnet features**
— the local replay runtime of `benchmarks/amm-arena/replay.py`, NOT
the frozen LiteSVM 0.18.4 of the upstream protocol. The
matched-runtime Crust cell stays pending, as in `manifest.json`.
Corpus: the frozen 105-call Arena corpus; figures are the 100 corpus
swaps. Receipts: `results/crust-local-vm.json` (before, committed on
the parent branch) and `results/crust-local-vm-muldiv.json` (after).

| Candidate | ELF bytes | Swap CU mean (logged) | Swap CU mean (ex log syscalls) | Swap CU range |
|---|---:|---:|---:|---:|
| Crust, general muldiv | 5,424 | 401.84 | 201.84 | 384–414 |
| Crust, quotient-bounded muldiv | 5,920 | 324.5 | 124.5 | 324–325 |

Init is unchanged at 261 CU. Every corpus swap takes the fast path
(the range collapses to 324–325). The accounting mean fell by 77.3
CU; it did **not** reach the sub-100 target — the remaining cost is
the entrypoint, the logging contract and the non-quote kernels, not
the divider. The size cost is +496 bytes (the fast path is inlined at
both swap sites).

## Known consequence outside this change's evidence

The draft-AMM image also changes (5,240 bytes, was 4,744), because
the lowering is shared. Its behavioral suites stay green
(`tests/test_draft_amm_muldiv.py`, the differential above), but the
byte pin in `tests/test_draft_amm_edits.py` compares the compiled
draft image against `native/receipts/draft-amm-802.json`, and that
receipt chain is cross-locked to the rivals receipt
(`rivals.join` requires local CU to equal 0sumTX's published
`crust_124_cu` for the old image), so it cannot be regenerated for a
faster image without breaking its own cross-check. That pin is left
failing on purpose here — re-pinning the 802 lane is a maintainer
decision for that benchmark, not something to paper over inside this
change. The 802 figures remain the historical record of the
pre-specialization image and are not mixed into the table above.
