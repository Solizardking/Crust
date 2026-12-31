# CA-03 differential harness

Pinned source: `rust-itertools/itertools` @
`1cfc0a7e9a18dc223a61af9edcb010337df59165` (itertools 0.16.1).
Toolchain: rustc 1.100.1 (20ddd0171 2026-11-25),
cargo 1.100.1 (3acc79c0c 2026-11-05).

## Commands
```
git clone https://github.com/rust-itertools/itertools.git research/crust-anything/ca03-itertools/itertools
git -C research/crust-anything/ca03-itertools/itertools checkout 1cfc0a7e9a18dc223a61af9edcb010337df59165
cd research/crust-anything/ca03-itertools/harness
cargo run --offline --quiet > ../differential-raw-output.txt
```
(`harness/Cargo.toml` uses the path dependency
`itertools = { path = "../itertools" }`, i.e. the pinned clone above;
`--offline` after the clone, no registry fetch. The clone is a local
input and is not committed.)

## Raw output
`differential-raw-output.txt` is the complete stdout: 9,970 lines
(pairwise `add`/`mul`/`max`/`min` over boundary hints, `add_scalar`/
`sub_scalar` over the full hint grid, 4 `position` rows, 6 `repeatn`
rows). Two fresh runs were byte-identical (SHA-256
`df783a5f3112e9b6b78e4558161b877ecc8a5cb8b1f5d1132d254ff413e30f42`).
`test_ca03.py::test_rust_differential_output` replays every line
against the generated Crust functions: 9,970/9,970 agree, 0 mismatches.

Arithmetic/error semantics covered explicitly: saturating add/sub/mul
at `usize::MAX`, checked add/mul overflow → `None`, `mul` with
`Some(0)` × `None` → `Some(0)`, `min` upper-bound fallback, `max`
upper bound dropped when either side is `None`.

AI disclosure: authored with AI coding-assistant support, verified
locally (pinned clone, offline cargo run, two byte-identical runs).
No payout details.
