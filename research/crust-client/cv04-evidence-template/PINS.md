# Pins — the CV-04 replay toolchain contract

A pin is the contract a CV-04 replay is checked against: the exact Crust
compiler, the exact interpreter/toolchain versions, and the exact host
target. The delivery's harness must verify every pin **before** building
anything and fail closed on any mismatch. Compute each value from the
checkout the replay runs in — never copy a hash from an unverified
secondary source. (The values below were computed in the Crust checkout at
`e2bf5f532c83ee13ae1c804a61855cd8586a8ccb` when this template was
pre-registered, and the compiler hash was confirmed identical to the one
recorded in CV-02's accepted receipt.)

## Required pins

| Item | Pinned value |
|---|---|
| Slot / issue | `CV-04` / https://github.com/Solizardking/Crust/issues/955 |
| Evidence pattern source | CV-02, `research/crust-client/host-interface/` (PR #874; acceptance replay PR #954) |
| Crust compiler SHA-256 (`compiler.version.compiler_sha256()`) | `b1eef74c507092b239e5efc691868be360a9d2f5381a7f3ec807530655e41583` |
| Python | `3.12.x` (CV-02 recorded `3.12.16`; the exact patch version observed must be recorded in the receipt) |
| rustc | `rustc 1.100.0 (0ef1bc386 2026-11-09)` |
| Host target | `x86_64-unknown-linux-gnu` |
| Native builds | checked Rust backend output compiled at `-Copt-level=0` and `-Copt-level=3`, deterministic flags (`--remap-path-prefix`, `-Cdebuginfo=0`) |
| Compared backends | independent Python reference, Crust interpreter (`compiler.interp`), Crust-emitted Python, native Rust `O0`, native Rust `O3` |

## Rules

- **Full hashes, always.** Short commit ids and abbreviated hashes are for
  prose, never for the pin table or a receipt.
- **The base commit is a pin too.** A conforming receipt records the exact
  Crust base commit the replay ran on (`crust_base_commit`); a replay on a
  different base is a different replay and must say so.
- **Changing a pin is a new replay.** Never edit a pin to match a moved
  toolchain and keep old results — re-run and record fresh values.
- **Two runs, byte-identical receipts.** Wall-clock timings are excluded
  from the receipt so it stays deterministic across runs (the CV-02
  convention); benchmark numbers, if any, are reported outside the receipt.
- **Zero mismatches.** Every parity section of the receipt must record
  `mismatches: 0`. Any non-zero mismatch fails the evidence, whatever the
  comparison count.
- **Toolchain drift is a finding, not a detail.** If the replay host's
  Python or rustc differs from the pins above, the receipt must record the
  observed versions and the evidence must be reviewed as a replay under a
  different toolchain, not silently treated as equivalent.
