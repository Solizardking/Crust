# BTC-R1: exact satoshi arithmetic and denomination checks

This offline fixture extends the three predicates from [#546](https://github.com/Solizardking/Crust/pull/546)
without changing their file. `replay.py` concatenates `research/crust-bitcoin/amount.crust`
and `units.crust` and type-checks them together with `compiler.interp.load_module`.
The new functions use the existing guards for exact sums, differences and unit splits.
There is no transaction construction, signing, wallet, deployment or network client.

## Reproduce

* Crust base and interpreter: `82d34db60200804d27b0e2325021de2011668f56` plus this directory.
* External comparison: [rust-bitcoin](https://github.com/rust-bitcoin/rust-bitcoin/tree/8f7d59aeb2d8765d84d76d90d9903ecc659eaf5e)
  at `8f7d59aeb2d8765d84d76d90d9903ecc659eaf5e`. Use a clean, separately obtained
  checkout. No third-party sources or binaries are vendored.
* Tested on Windows 11 ARM64 (build 26300), x64 CPython 3.12.16 and
  `rustc 1.90.0 (1159e78c4 2025-09-14)`, host `x86_64-pc-windows-gnu`, LLVM 20.1.8.
  Python 3.10+ and a working Rust compiler/linker on PATH are required. No pip packages or Cargo.

From the Crust root with the pinned rust-bitcoin directory at `../rust-bitcoin`:

```sh
rustc -vV
python -V
PYTHONPATH=. python -B research/crust-bitcoin/test_amount.py -v
python -B tests/btc_r1/test_r1.py -v
python -B tests/btc_r1/replay.py ../rust-bitcoin --export ../btc-r1-results
```

In PowerShell, set `$env:PYTHONPATH = '.'` separately and omit `PYTHONPATH=.`.
`--export` is optional and requires a new output directory. `comparison.tsv`
contains every input, Crust output, actual Rust output and integer expectation.
The replay verifies the Rust source fingerprint **before** building the local
`internals/build.rs` version macro generator. It builds only `bitcoin-internals` 0.8.3 and
`bitcoin-units` 0.7.0 with `std` and `alloc` via rustc and the small `reference.rs` driver.
The external crates are CC0-1.0. No registry or online dependency resolution is needed.

## Domain and observable results

* Unsigned u64 inputs, inclusive amount range `0..=2100000000000000` sat.
  `U64_MAX` is a rejected-result sentinel, outside every valid result range.
  In the exported columns a dash means rejection. A numeric zero is never a rejection.
* `sat x` checks construction against `Amount::from_sat`. `pair a b` checks exact
  `checked_add` and `checked_sub`, in that order, for constructible operands. If either
  operand is invalid, both outputs reject at construction; Rust is **not** called
  with an invalid `Amount`. The Crust result flags must agree with the original predicates.
* `unit symbol decimal raw` tests two directions independently: decimal input against
  `Amount::from_str_in`, then raw satoshis against `Amount::to_string_in`. The second
  leg never uses the parsed value. Local codes 0–4 map to sat, bit, mBTC, cBTC, BTC;
  scales are respectively 1, 100, 100000, 1000000, 100000000 sat. The native input is
  `(unit, whole, remainder_in_sats)` with `remainder < scale`. Crust checks the bound
  **before** multiplication. The Python adapter renders exact native quotient/remainder
  pairs without floats, removing only insignificant fractional zeros. Crust does not parse text.
* The 37 sorted inputs include zero, one, the immediate neighbours of every scale,
  the cap minus each scale and its neighbours, the cap and its neighbours, two large
  u64 values and ordinary integers. The matrix includes all ordered pairs and every unit.

| Example | Result in all three columns |
| --- | --- |
| `pair 2099999999999999 1` | `2100000000000000 2099999999999998` |
| `pair 2100000000000000 1` | `- 2099999999999999` |
| `pair 1 2` | `3 -` |
| `unit BTC 0.00000001 1` | `1 0.00000001` |
| `unit BTC 1.23456789 123456789` | `123456789 1.23456789` |
| `unit BTC 21000000.00000001 2100000000000001` | `- -` |

## Local receipt

Two original tests and three new tests passed. 37 construction rows, 1,369 pair rows and
185 unit rows produced **3,145 output fields: 1,600 accepted, 1,545 rejected, zero mismatches**.
Rejections comprise 3 constructions, 738 sums, 774 differences, 15 decimal inputs and
15 reverse conversions. Invalid unit codes and noncanonical component tuples are
native-only tests, not counted as Rust comparisons. Missing, extra and altered reference
outputs fail the replay. The four-column table is emitted as ASCII with LF line endings.

SHA-256 receipt: single-file inputs use LF normalization. For source groups, hash each
sorted relative POSIX path, NUL, LF-normalized content, NUL into a single stream.
The interpreter group covers the seven imported modules named in `replay.py`;
the Rust group covers all 43 `.rs` files under `units/` and `internals/`.

```text
units + internals Rust sources: c31cc553af167c8589d0acd42a085ab587e9e2aa5b4a358b34d808207f02fc83
Crust interpreter: 31e9496f995d6f89078ede9df12b7884f0f27864eedcb3a8adad800b7c1c39ff
amount.crust eb9a79ba71533f128fcdad5a9da484024e88ae9743655bfd81a04813291aa44a
units.crust 00396440c9b95ae220250f7e60e3d352163de1db48ca14756f27070d08eba536
reference.rs 0b5654e7ef73ef4ba58d27dea2329b9d22fe6ddf054b655873692b14cb04bb09
replay.py d218f37d693a4f63e90c3232c1f2d42f4f97a57f2436eb1b0bb5e30a40fea74f
test_r1.py 3ea35967755758b21653be589af8c42a7ee4fdb7b2222a38350b836a217a0b4d
comparison.tsv 616760f85f0ae152615ca1867847495c8542f527361f3b69b1db3c00b375eebf
```

Finite observations only. No signed amounts, arbitrary string grammar, sub-satoshi
fractions, other denominations, error-message equivalence, formal proof, compiled
chain artifact or consensus equivalence. This is an independent fixture, not an
endorsement by rust-bitcoin. AI assistance was used for implementation, testing and documentation.
