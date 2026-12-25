# Crust Anything — CA-10: `rust-lang/libm` Automatic Lowering & Differential Evidence

Independent research submission for **Solizardking/Crust#521 (`CA-10`)**. Not affiliated with or endorsed by `rust-lang/libm`, Blood Anything, or upstream maintainers.

## Pinned Source & Toolchain
- **Source repo:** `https://github.com/rust-lang/libm`
- **Pinned commit:** `8f7436d260f000f054042545bb6e4c0d99fe35b2` (MIT license preserved in `LICENSE-libm-MIT.txt`)
- **Host / OS:** Fedora 44, Linux `x86_64` (8 cores)
- **Python:** `3.14.7`
- **Rust:** `rustc 1.101.0 (4fe83d837 2026-12-22)` / `x86_64-unknown-linux-gnu` (`default-features = false, features = ["force-soft-floats"]`, `CARGO_NET_OFFLINE=true`)
- **Lean:** `4.36.0` (matching `lean-toolchain`)

## Funnel Counts (All Denominators Preserved)

| Stage | Count | Denominator | Notes |
|---|---:|---:|---|
| Files scanned (`libm/src/math/**/*.rs`) | **168** | 168 | Static scan; `33` `#[cfg(test)] mod` blocks excluded |
| Total non-test bodies inventoried | **443** | 443 | **`413` in `mod.rs`-referenced files + `30` in unreferenced legacy standalone files** (`inventory.json`) |
| Lowerable IEEE-754 bit-level candidates (`f16`/`f32`/`f64`) | **33** | 413 | Exact 1-to-1 match after `mod.rs` active-module filtering (`33 / 443` total) |
| **Generated automatically** (`.crust`, unique) | **33** | 413 | `copysign`, `fabs`, `fmin`, `fmax`, `fminimum`, `fmaximum`, `fminimum_num`, `fmaximum_num`, `trunc`, `floor`, `ceil` × (`f16`/`f32`/`f64`); zero hand-ported bodies |
| **Type-checked** (`compiler.interp.load_module`) | **33** | 413 | Whole generated module passes parser + typechecker |
| **Executable** (`compiler.interp.call`) | **33** | 413 | Pure checked-`u64` arithmetic; zero overflow/underflow paths |
| **Runtime-tested** (exact bit-for-bit) | **33** | 413 | `22` vs **unmodified `rust-lang/libm` crate** (`7,612 / 7,612` exact, `0` mismatches) + `11` `f16` vs Python IEEE-754 ref (**`9,604 / 9,604`** in `differential_report.json`) |
| **Formally proved** (Lean 4.36.0 + `Std.Tactic.BVDecide`, zero `sorry`) | **6** | 413 | `fabs` & `copysign` across `f16`/`f32`/`f64` (`CA10Proofs.lean`) |
| **Blocked** (kept in denominator) | **410** | 443 | `380` in `mod.rs`-referenced files + `30` in unreferenced legacy standalone files |

### Blocked-Reason Breakdown (410 / 443)
- `support_trait_or_infra`: 151
- `native_float_transcendental_or_bit_ops`: 131
- `unreferenced_legacy_standalone_file`: 30 (files not declared via `mod` in `libm/src/math/mod.rs`)
- `imperative_loop_unsupported_in_core_crust`: 27
- `arch_specific_backend`: 24
- `generic_template_source`: 23
- `float_width_exceeds_u64_f128`: 11
- `arch_dispatch_macro_with_transcendental_or_complex_body`: 8
- `generic_function_signature`: 3
- `macro_invocation_unsupported`: 1
- `non_scalar_or_unsupported_signature`: 1

## Representation & FP Policy (Explicit)
- Crust's core layer (`compiler/typecheck.py`) supports `u64`, `bool`, and `str` only — no native `f16`/`f32`/`f64`/`f128`, bitwise ops, or loops.
- `f16` (16-bit), `f32` (32-bit), and `f64` (64-bit) values are represented as exact unsigned bit patterns inside checked `u64`, with explicit range guards (`assert(x <= MAX_BITS)`) for `f16` and `f32`.
- `f128` remains explicitly blocked because 128-bit values exceed `u64`.
- IEEE-754 `<` handles `±0.0` equality and returns `false` when either operand is NaN.
- `fmin`/`fmax`/`fminimum`/`fmaximum`/`fminimum_num`/`fmaximum_num` return the selected NaN bit pattern unchanged, matching `rustc 1.101.0 -O` on `x86_64` (`libm/src/math/generic/fmin.rs` explicitly excludes sNaN handling).
- `trunc`/`floor`/`ceil` lower exact IEEE-754 rounding via checked `u64` division/modulo by a recursive `_pow2(k)` helper (zero bitwise ops, zero loops, zero overflow/underflow paths for valid in-width inputs).

## Reproducible Commands
Run from repo root (`Solizardking/Crust` fork), with `rust-lang/libm` checked out at `8f7436d260f000f054042545bb6e4c0d99fe35b2`:

```bash
python3 -I -B research/crust-anything/libm/inventory.py <path-to-libm> research/crust-anything/libm/inventory.json
python3 -I -B research/crust-anything/libm/lower_libm.py research/crust-anything/libm/inventory.json research/crust-anything/libm/generated --crust-root .
python3 -I -B research/crust-anything/libm/run_differential.py research/crust-anything/libm/generated/lowering_receipt.json research/crust-anything/libm/differential_report.json --crust-root .
python3 -I -B research/crust-anything/libm/test_ca10.py -v
LEAN_NUM_THREADS=1 lean research/crust-anything/libm/CA10Proofs.lean
```

All artifact digests are recorded in `SHA256SUMS.txt` (verified by `test_ca10.py`).
Lean axiom audit (`#print axioms`): zero `sorryAx`, zero Mathlib; each theorem uses `[propext, Classical.choice, Quot.sound]` plus the generated `Std.Tactic.BVDecide` SAT certificate axiom (`*.bv_decide.ax_1_5`).

## Limitations & Scope Caveats
- Scoped subset (`33 / 413` `mod.rs`-referenced bodies = `8.0%`; `33 / 443` total inventoried non-test bodies = `7.4%`) covering pure IEEE-754 bit-level sign/magnitude/comparison/rounding functions (`copysign`, `fabs`, `fmin`, `fmax`, `fminimum`, `fmaximum`, `fminimum_num`, `fmaximum_num`, `trunc`, `floor`, `ceil` for `f16`/`f32`/`f64`). Transcendentals, loops, `arch/` intrinsics, `support/` traits, and `f128` remain blocked until Crust adds native floats, bitwise ops, loops, or wider integers.
- Differential checks use benign local synthetic boundary, fractional, and seeded random bit patterns. All `22` `f32`/`f64` functions were verified against the **unmodified `rust-lang/libm` crate** compiled offline (`build.rs` audited: emits `cfg` flags only). `f16` (`11` functions) is verified against a Python IEEE-754 reference because `f16` is feature-gated on stable `rustc`.
- Offline, local synthetic research only — no live systems, deployment, keys, signing, or transactions.

## AI Assistance Disclosure
This submission was built with AI assistance (Antigravity + DeepSeek swarm review via OrcaRouter). Every script, inventory count, lowered `.crust` artifact, `rustc 1.101.0` differential check (`7,612 / 7,612` vs unmodified `libm` crate; `9,604 / 9,604` full suite), and Lean 4.36.0 proof was executed and verified locally on the host listed above and committed with `git commit -s`.
