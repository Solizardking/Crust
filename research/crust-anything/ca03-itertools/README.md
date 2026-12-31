# CA-03 (#514): rust-itertools/itertools automatic translation

Pinned source: `rust-itertools/itertools` @
`1cfc0a7e9a18dc223a61af9edcb010337df59165` (itertools 0.16.1,
MIT OR Apache-2.0; licenses preserved verbatim).
Dependency: `either 1.0` (`default-features = false`).
Features inventoried: default (`use_std` = `use_alloc` + `either/use_std`).
Toolchain: rustc 1.100.1 (20ddd0171 2026-11-25), cargo 1.100.1
(3acc79c0c 2026-11-05), target x86_64-unknown-linux-gnu (usize = u64).

## Counts (separate, blocked kept in denominator)
- Inventory: 661 fn bodies in `src/**/*.rs` (`inventory.json` / `.tsv`,
  stable IDs `file:line:name`; trait declarations without bodies excluded)
- Supported / generated: 12 Rust fn bodies → 33 Crust functions
  (0 hand-ported bodies counted; all emitted by `lower_itertools.py`,
  which refuses to emit if the exact pinned source patterns are absent)
- Type-checked: 33 · Executable: 33 · Runtime-tested: 33 · Formally proved: 0
- Blocked: 649 fn bodies, by reason:
  - method on generic iterator/state outside subset: 492
  - generic type parameters outside subset: 115
  - outside documented pure-arithmetic subset: 27
  - unsafe code outside subset: 6
  - test-only body: 6
  - macro invocation in body: 2
  - allocation/collection outside subset: 1

## Subset (research scope: pure iterator arithmetic, bounded sequences)
1. `src/size_hint.rs` — all 6 bodies: `add`, `add_scalar`, `sub_scalar`,
   `mul`, `max`, `min`. Saturating low bound; checked upper bound with
   exact `Option` semantics, including `mul`'s `Some(0)`-times-`None`
   rule and `min`'s `a_upper.or(b_upper)` fallback.
2. `src/with_position.rs` — `Position::{is_exactly_one, is_middle,
   is_first, is_last}`.
3. `src/repeatn.rs` — `RepeatN::next` remaining-count transition
   (`n > 1 → n-1`, else `0`) and `RepeatN::size_hint` (`(n, Some(n))`).

Encoding: Crust has `u64`/`bool`/`str` only (no tuples/`Option`), so a
`SizeHint` is lowered to component functions `*_low` / `*_hi_present` /
`*_hi` taking `(low, hi_present, hi)`. No sentinel is used:
`Some(usize::MAX)` stays distinct from `None`. Saturating/checked
arithmetic is implemented with guarded checked Crust arithmetic, so no
generated function can trap on overflow/underflow for any u64 input.

## Rust/Crust differential
`harness/` runs deterministic synthetic inputs (0, 1, 2, 3, 4, 10,
2^32−1, 2^32, 2^63, MAX−1, MAX; present/absent upper bounds) against the
pinned crate: 9,970 output lines, two fresh runs byte-identical
(SHA-256 `df783a5f3112e9b6b78e4558161b877ecc8a5cb8b1f5d1132d254ff413e30f42`).
`test_ca03.py` checks every line against the generated Crust functions
in Crust's parser/typechecker/interpreter, plus boundary grids and two
negative controls (mutated semantics must change results). 8/8 tests pass.
See `DIFFERENTIAL.md` for commands. `size_hint` is a private module
upstream, so the harness loads its exact pinned source file via
`#[path]`; `Position`/`repeat_n` use the public API.

## Reproduce
```
git clone https://github.com/rust-itertools/itertools.git research/crust-anything/ca03-itertools/itertools
git -C research/crust-anything/ca03-itertools/itertools checkout 1cfc0a7e9a18dc223a61af9edcb010337df59165
python3 research/crust-anything/ca03-itertools/lower_itertools.py research/crust-anything/ca03-itertools/itertools
cd research/crust-anything/ca03-itertools/harness && cargo run --offline --quiet > ../differential-raw-output.txt && cd ../../../..
PYTHONPATH=. python3 -m unittest discover -s research/crust-anything/ca03-itertools -p 'test_*.py' -v
```
(The `itertools/` clone is a local input, not part of this PR; do not
commit it. Generated artifact SHA-256 is recorded in `receipt.json`.)

## Limitations & AI disclosure
Source-level inventory (not HIR/MIR; cfg-gated bodies are counted once
per source declaration, features above); `usize` modelled as `u64`
(64-bit target only); component-function encoding is not a `SizeHint`
value representation; element/clone semantics of `RepeatN::next` are
outside the subset (only the count transition is lowered); no formal
proofs; no live systems, funds, keys, signing, or deployment; no
unreviewed build scripts or macros were run (itertools has no build.rs;
harness builds offline against the pinned clone only).
Authored with AI coding-assistant support, verified locally against
Crust's parser/typechecker/interpreter and the pinned Rust crate.
Signed-off commit. No payout details in this PR.
