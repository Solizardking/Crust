# Crust Anything — CA-10: `rust-lang/libm` Automatic Lowering & Differential Evidence

Independent research submission for **Solizardking/Crust#521 (`CA-10`)**. Not affiliated with or endorsed by `rust-lang/libm`, Blood Anything, or upstream maintainers.

## Pinned Source & Toolchain
- **Source repo:** `https://github.com/rust-lang/libm`
- **Pinned commit:** `8f7436d260f000f054042545bb6e4c0d99fe35b2` (MIT license preserved in `LICENSE-libm-MIT.txt`)
- **Host / OS:** Fedora 44, Linux `x86_64` (8 cores)
- **Python:** `3.14.7`
- **Rust:** `rustc 1.101.0 (4fe83d837 2026-12-22)` (minimal profile; zero unreviewed build scripts or proc macros run)
- **Lean:** `4.36.0` (matching `lean-toolchain`)

## Funnel Counts (All Denominators Preserved)

| Stage | Count | Denominator | Notes |
|---|---:|---:|---|
| Files scanned (`libm/src/math/**/*.rs`) | **168** | 168 | Static scan; `33` `#[cfg(test)] mod` blocks excluded |
| Active function bodies inventoried | **443** | 443 | Full denominator preserved (`inventory.json`) |
| Syntactic IEEE-754 bit-level candidates (`f16`/`f32`/`f64`) | **28** | 443 | Includes 4 duplicate legacy filenames (`copysignf16.rs`, `copysignf.rs`, `fabsf16.rs`, `fabsf.rs`) |
| **Generated automatically** (`.crust`, unique) | **24** | 443 | Zero hand-ported bodies counted as automatic |
| **Type-checked** (`compiler.interp.load_module`) | **24** | 443 | Whole generated module passes parser + typechecker |
| **Executable** (`compiler.interp.call`) | **24** | 443 | Pure checked-`u64` arithmetic; zero overflow/underflow paths |
| **Runtime-tested** (exact bit-for-bit) | **24** | 443 | 16 vs `rustc 1.101.0` (`f32`/`f64`) + 8 vs Python IEEE-754 `f16` ref (**9,310 / 9,310 exact bit matches, 0 mismatches**) |
| **Formally proved** (Lean 4.36.0, zero `sorry`) | **6** | 443 | `fabs` & `copysign` across `f16`/`f32`/`f64` (`CA10Proofs.lean`) |
| **Blocked** (kept in denominator) | **419** | 443 | See blocked-reason breakdown below |

### Blocked-Reason Breakdown (415 non-candidate + 4 duplicate legacy filenames)
- `native_float_transcendental_or_bit_ops`: 157
- `support_trait_or_infra`: 151
- `imperative_loop_unsupported_in_core_crust`: 27
- `arch_specific_backend`: 24
- `generic_template_source`: 23
- `arch_dispatch_macro_with_transcendental_or_complex_body`: 18
- `float_width_exceeds_u64_f128`: 10
- `generic_function_signature`: 3
- `macro_invocation_unsupported`: 1
- `non_scalar_or_unsupported_signature`: 1
- `duplicate_legacy_standalone_file`: 4 (`copysignf16.rs`, `copysignf.rs`, `fabsf16.rs`, `fabsf.rs` — identical public symbol names already defined in `copysign.rs` / `fabs.rs`)

## Representation & FP Policy (Explicit)
- Crust's core layer (`compiler/typecheck.py`) supports `u64`, `bool`, and `str` only — no native `f16`/`f32`/`f64`/`f128`, bitwise ops, or loops.
- `f16` (16-bit), `f32` (32-bit), and `f64` (64-bit) values are represented as exact unsigned bit patterns inside checked `u64`, with explicit range guards (`assert(x <= MAX_BITS)`) for `f16` and `f32`.
- `f128` remains explicitly blocked because 128-bit values exceed `u64`.
- IEEE-754 `<` comparison handles `±0.0` equality and returns `false` when either operand is NaN.
- NaN canonicalization returns the selected NaN bit pattern unchanged, matching `rustc 1.101.0 -O` on `x86_64` (where `res * 1.0` preserves input NaN payloads/quiet bits); `libm/src/math/generic/fmin.rs` explicitly excludes sNaN handling.

## Reproducible Commands
Run from repo root (`Solizardking/Crust` fork), with `rust-lang/libm` checked out at `8f7436d260f000f054042545bb6e4c0d99fe35b2`:

```bash
python3 -I -B research/crust-anything/libm/inventory.py <path-to-libm> research/crust-anything/libm/inventory.json
python3 -I -B research/crust-anything/libm/lower_libm.py research/crust-anything/libm/inventory.json research/crust-anything/libm/generated --crust-root .
python3 -I -B research/crust-anything/libm/run_differential.py research/crust-anything/libm/generated/lowering_receipt.json research/crust-anything/libm/differential_report.json --crust-root .
LEAN_NUM_THREADS=1 lean research/crust-anything/libm/CA10Proofs.lean
```

## Limitations & Scope Caveats
- This is a **scoped subset** (`24 / 443` active bodies, `5.4%`) covering the pure IEEE-754 bit-level comparison/sign/magnitude family (`copysign`, `fabs`, `fmin`, `fmax`, `fminimum`, `fmaximum`, `fminimum_num`, `fmaximum_num` for `f16`/`f32`/`f64`). Transcendentals, loops, `arch/` intrinsics, `support/` traits, and `f128` remain blocked until Crust adds native floats, bitwise ops, loops, or wider integers.
- Differential checks run benign local synthetic boundary + seeded random bit patterns against standalone `rustc 1.101.0` code mirroring `libm/src/math/generic/*.rs` verbatim (no `build.rs` or proc macros executed). `f16` is checked against a Python IEEE-754 reference because `f16` is feature-gated on stable `rustc`.
- Offline, local synthetic research only — no live systems, deployment, keys, signing, or transactions.

## AI Assistance Disclosure
This submission was built with AI assistance (Antigravity). Every script, inventory count, lowered `.crust` artifact, `rustc 1.101.0` differential check (`9,310 / 9,310` exact matches), and Lean 4.36.0 proof was executed and verified locally on the host listed above and committed with `git commit -s`.


## Direct Unmodified `rust-lang/libm` Crate Verification
In addition to `run_differential.py`, all **16 `f32`/`f64`** generated `.crust` functions were verified directly against the **unmodified `rust-lang/libm` crate** @ `8f7436d260f000f054042545bb6e4c0d99fe35b2`, compiled offline with:
- `CARGO_NET_OFFLINE=true cargo build --release`
- `default-features = false, features = ["force-soft-floats"]`
- `rustc 1.101.0 (4fe83d837 2026-12-22)` / `x86_64-unknown-linux-gnu`
- Result (`real_libm_crate_receipt.json`): **`7,012 / 7,012` exact bit-for-bit matches (`0` mismatches)**.
- Module-graph audit (`libm/src/math/mod.rs`): `copysignf16.rs`, `copysignf.rs`, `fabsf16.rs`, and `fabsf.rs` are unreferenced legacy standalone files (active modules are `copysign.rs` and `fabs.rs`).
