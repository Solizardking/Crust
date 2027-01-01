# RUNNER.md — openly documented compatible runner (CUDA-03)

**Bounty:** CUDA-03 — issue [#365](https://github.com/Solizardking/Crust/issues/365)
**Evidence package:** `Solizardking/Crust` PR [#897](https://github.com/Solizardking/Crust/pull/897)
**Pinned revision:** `42786cc8aaf83bbaa2dafc9eedb1a82eb366f88e` of
[`Solizardking/cuda-Crust`](https://github.com/Solizardking/cuda-Crust)

This document is the **openly documented compatible runner** requested in the
maintainer review of PR #897. Together with `reproduce.ps1` (same directory) it
is the complete, self-contained recipe for rebuilding the submitted artifacts
on a second machine and checking them against `manifest.json`.

## 0. Honest scope statement (read first)

- **No third-party independent reproduction has been performed yet.** The
  submitted evidence is two clean builds on *one* host. This runner exists so
  that a second party *can* reproduce it; until someone runs it and reports
  results, we make **no claim of independent reproducibility**.
- **Runtime execution is not part of this runner.** The reference host has no
  NVIDIA GPU (Intel UHD Graphics 620 only) and the bounty terms are
  offline/synthetic only. What is reproduced is **device compilation → PTX/LL
  artifacts**, not kernel execution.
- Determinism is claimed **only** for the pinned revision + pinned toolchain +
  pinned flags in `manifest.json` — not for arbitrary toolchain upgrades.
- Six CI jobs on PR #897 sit in `action_required`: GitHub only lets
  write-access maintainers approve first-contributor workflow runs. The
  contributor cannot trigger them; they need a maintainer click.

## 1. Host requirements

| Requirement | Notes |
|---|---|
| Windows 10/11 x64 | Reference host: Windows 11 Pro Education 26H2 (build 26300). The recipe mirrors `.github/workflows/windows.yml`, so Windows is the supported runner. |
| Visual Studio Build Tools 2022 | workload `Microsoft.VisualStudio.Workload.VCTools` with `--includeRecommended` (provides `vcvars64.bat`, `cl 19.44.35230`, SDK 10.0.26100.0) |
| Disk / RAM | ~10 GB free disk (toolchain + two build trees), ≥8 GB RAM |
| Network | only for the SHA-256-pinned downloads in §3 |
| GPU | **not required** (device compile only) |

## 2. Check out the pinned revision and place the example

```powershell
git clone https://github.com/Solizardking/cuda-Crust.git
cd cuda-Crust
git checkout 42786cc8aaf83bbaa2dafc9eedb1a82eb366f88e
git status --porcelain     # must be empty
```

Then copy this package (the directory containing `RUNNER.md`) to:

```
<repo>/cuda-oxide/crates/rustc-codegen-cuda/examples/affine_i32/
```

That is the example's canonical path (also carried by
`Solizardking/cuda-Crust` PR #5). The extra files (`manifest.json`, `evidence/`,
`*.ptx`, `*.ll`) are ignored by the source-tree hash, which covers only
`*.rs`, `*.toml` and `Cargo.lock`.

> **Where the scripts run matters.** Both scripts detect their checkout
> context and never emit a false REJECT:
>
> - **In place** inside `Solizardking/Crust` (where the package is published),
>   or in a **shallow clone** (`git clone --depth 1`), `verify-artifact.ps1`
>   reports `VERDICT: INCOMPLETE` and exits **2**: the git-bound checks
>   (pinned revision, source tree) need a cuda-Crust checkout with full
>   history — the steps above. The artifact/PTX checks still run everywhere.
> - `reproduce.ps1` additionally requires the cuda-Crust layout; run it from
>   `cuda-oxide/crates/rustc-codegen-cuda/examples/affine_i32/`, otherwise it
>   exits **2** with the same guidance (never a false REJECT).

## 3. Provision the pinned dependencies (SHA-256 verified)

Canonical recipe: the **"Provision CUDA 13.3.1, LLVM 23.1.6, and libffi on
cache miss"** step of `.github/workflows/windows.yml` at the pinned revision.
It downloads only files whose SHA-256 it verifies. Summary:

**libffi 3.8.2** → `<deps>/libffi/{lib,bin}`

| File | URL | SHA-256 |
|---|---|---|
| `libffi-3.8.2-x86-64bit-msvc-binaries.zip` | `https://github.com/libffi/libffi/releases/download/v3.8.2/libffi-3.8.2-x86-64bit-msvc-binaries.zip` | `1c1e4f611ea669209d40572188a46f08b176b0197f131f8e1461b85246b92016` |

Extract: `libffi-8.lib` → `lib/libffi-8.lib` **and** `lib/ffi.lib`;
`libffi-8.dll` → `bin/`.

**LLVM 23.1.6** → `<deps>/llvm/` (extract with `--strip-components=1`)

| File | URL | SHA-256 |
|---|---|---|
| `clang+llvm-23.1.6-x86_64-pc-windows-msvc.tar.zst` | `https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.6/clang%2Bllvm-23.1.6-x86_64-pc-windows-msvc.tar.zst` | `7623f582089983c1cb51030cf1996514b19464e5669099571b399e8543770155` |

**CUDA 13.3.1 redist subset** → `<deps>/cuda/` (base
`https://developer.download.nvidia.com/compute/cuda/redist`)

| Component | Relative path | SHA-256 |
|---|---|---|
| cuda_crt | `cuda_crt/windows-x86_64/cuda_crt-windows-x86_64-13.3.73-archive.zip` | `9227ec7c80db10b7cb0d4ee71ed62ec7ae36e67890216413ab6f9afa35d577f0` |
| cuda_cudart | `cuda_cudart/windows-x86_64/cuda_cudart-windows-x86_64-13.3.29-archive.zip` | `1feb7dd266813ffe8dbc24e115183a5ac35a4795c8d34aca0df85ab616b64d9c` |
| cccl | `cccl/windows-x86_64/cccl-windows-x86_64-13.3.3.4.1-archive.zip` | `48fab83097a636c4119da28bd3c9c9af9327e34c1efed17a14449cc2956ca6d1` |
| cuda_nvcc | `cuda_nvcc/windows-x86_64/cuda_nvcc-windows-x86_64-13.3.73-archive.zip` | `270214eaee58e49f8fca52a910a46afbfab227858e70897cba8afae10826280b` |
| libcurand | `libcurand/windows-x86_64/libcurand-windows-x86_64-10.4.3.29-archive.zip` | `d3c518485188990666cf9ad848dab40cd0f686a6760344a52fc9eed24acc5b49` |
| libnvvm | `libnvvm/windows-x86_64/libnvvm-windows-x86_64-13.3.73-archive.zip` | `ca8f11d5173ac16a166be8fafefbf9676542a097de1fce61b3f17696dffc1f27` |
| libnvjitlink | `libnvjitlink/windows-x86_64/libnvjitlink-windows-x86_64-13.3.33-archive.zip` | `43bc22509507c138c86885191bb2709b5d23506ea6abdc8bc64d9960e2b63363` |

Layout after extraction (the same list `windows.yml` verifies):
`cuda/include/{cuda.h,curand.h}`, `cuda/bin/{nvcc.exe,ptxas.exe}`,
`cuda/nvvm/libdevice/libdevice.10.bc`, `llvm/bin/{llc.exe,opt.exe,lld-link.exe,clang.exe,libclang.dll}`,
`libffi/lib/{ffi.lib,libffi-8.lib}`, `libffi/bin/libffi-8.dll`.

## 4. Rust toolchain + cargo-oxide

```powershell
# rustup 1.29.2 (sha256 00f139da614dced87d3c3d4121c43eebdac3c1bf8a5ee86b9d80dfd71c8d70fd
# for rustup-init.exe), then the repo's rust-toolchain.toml pins the rest:
rustup toolchain install 1.99.1     # channel = "1.99.1" in rust-toolchain.toml

# cargo-oxide 0.5.0, built from the pinned workspace (run from cuda-oxide/):
cd cuda-oxide
cargo install --path crates/cargo-oxide --locked
cargo oxide setup                    # builds the rustc-codegen-cuda backend DLL
cargo-oxide --version                # must print: cargo-oxide 0.5.0
```

> The workspace defines `[alias] oxide = "run --package cargo-oxide --"` in
> `cuda-oxide/.cargo/config.toml`, so `cargo oxide …` must be invoked from
> `cuda-oxide/` (that is where the build command in §6 runs).

Reference binaries recorded on the submission host
(`evidence/env/env-pins.txt`):

| Tool | Recorded value |
|---|---|
| rustc | `rustc 1.99.1 (58cf8f9c3 2026-10-13)` |
| cargo | `cargo 1.99.1 (5f94df478 2026-08-27)` |
| cargo-oxide | `cargo-oxide 0.5.0` (exe `ba064417…6d00a` on that host) |
| backend DLL | `rustc_codegen_cuda.dll` `44187220…abf1b` |
| llc / opt / lld-link | LLVM `23.1.6` |
| nvcc | `Cuda compilation tools, release 13.3, V13.3.73` |

`reproduce.ps1` checks the *versions* (not the local exe hashes, which are
build-path dependent) before building.

## 5. Environment (what `reproduce.ps1` sets for you)

Same variables as `windows.yml` / the submission host:

```
CUDA_PATH / CUDA_HOME / CUDA_TOOLKIT_PATH = <deps>/cuda
LIBCLANG_PATH                            = <deps>/llvm/bin
CUDA_OXIDE_LLC                           = <deps>/llvm/bin/llc.exe
CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER = <deps>/llvm/bin/lld-link.exe
LIBFFI_LIB_DIR                           = <deps>/libffi/lib
LIBFFI_BIN_DIR                           = <deps>/libffi/bin
LIB     = <deps>/libffi/lib;<deps>/cuda/lib/x64;$LIB
INCLUDE = <deps>/cuda/include;$INCLUDE
PATH    = <deps>/cuda/bin/x64;...;<deps>/llvm/bin;<deps>/libffi/bin;...;$PATH
CARGO_INCREMENTAL = 0                   (RUSTFLAGS / CARGO_BUILD_TARGET unset)
+ vcvars64.bat x64 (MSVC developer environment)
```

## 6. Run the reproduction

```powershell
# from <repo>/cuda-oxide/crates/rustc-codegen-cuda/examples/affine_i32
powershell -File reproduce.ps1 -DepsRoot C:\cuda-oxide-ci-deps
```

`reproduce.ps1` performs, in order:

1. verifies git `HEAD` equals the pinned revision and the required dependency
   files exist;
2. activates the pinned environment (§5) and checks rustc/cargo-oxide/llc/nvcc
   versions;
3. **build 1** — wipes pipeline outputs, creates a *fresh empty*
   `CARGO_TARGET_DIR`, runs `cargo oxide build affine_i32 --arch sm_86` with
   `CARGO_INCREMENTAL=0`, saves the artifacts;
4. **build 2** — repeats with a second fresh empty `CARGO_TARGET_DIR`;
5. **raw byte-for-byte comparison** of build 1 vs build 2 (no normalization),
   then SHA-256 of each artifact vs `manifest.json`;
6. runs `verify-artifact.ps1` (source-tree hash, artifact hashes, PTX
   `.target`/`.version`, `mad` line, pinned revision).

Exit code `0` = **PASS**, `1` = **REJECT**, `2` = **INCOMPLETE** (wrong
checkout location or shallow clone — see §2; nothing was disproved, some
git-bound check simply could not run). Use `-SkipBuild` to run only
steps 1, 2 and 6 against the committed artifacts.

## 7. Expected result

```
build1 exit=0   build2 exit=0
RAW COMPARISON: ALL_ARTIFACTS_BYTE_IDENTICAL
  affine_i32.ptx    2067 B  b140c0f148e11db05dba8ff4bdeccfb97caafdafeaa6b06a54c6e4e334817f55
  affine_i32.ll     6135 B  66e76177425cb5c72f156895014ed6b5d2b9d09a3d90c188fd6d247a9c3f4987
  affine_i32.opt.ll 4386 B  cf23ff9f004c2ba85913284e42509d53df7c46df5dcc781e02f85b1d411dca42
verify-artifact.ps1: VERDICT: PASS
```

Any deviation (a different hash, a REJECT) is a real signal — please report it
with the host OS, `rustc -V`, `cargo oxide --version`, `llc --version`,
`nvcc --version` and the full `reproduce.ps1` output.

**Documented exception: checkout-path-dependent tokens in the LL artifacts.**
A rebuild at a *different* checkout path differs from the committed copies in
exactly two token classes (and nothing else):

1. **`ModuleID` line 1 of `affine_i32.opt.ll`** — the `opt` pass records the
   absolute path of its input file:

   ```
   ; ModuleID = '<checkout>\cuda-oxide\crates\rustc-codegen-cuda\examples\affine_i32\affine_i32.ll'
   ```

2. **Crate-disambiguator tokens in mangled symbol names** — rustc derives a
   hash from each local crate's root path and embeds it in symbols as
   `Cs` + alphanumerics + `_` (e.g. `CsjsqjQWmZaBS_10affine_i32`). Both
   `affine_i32.ll` and `affine_i32.opt.ll` contain these; their *length* never
   changes, only the characters.

Every other byte is identical, and two builds on the same machine remain
byte-identical to each other. The tooling makes this loud instead of failing:

- `reproduce.ps1` compares build1 vs build2 **raw** (must be byte-identical),
  then against the manifest: when the raw pins differ it re-hashes the file
  after the documented normalization (`manifest.normalization`: line 1 →
  `<BUILD PATH>`, `Cs[0-9A-Za-z]+_` → `Cs<DISAMBIG>_`) and prints a `NOTE`
  with the local `ModuleID` line and the matching `sha256_normalized`;
- `verify-artifact.ps1` checks the exact `sha256` **first**; only on a
  mismatch does it fall back to `sha256_normalized`. Any byte outside the two
  documented token classes still fails → `REJECT`. `affine_i32.ptx` has no
  path-dependent token at all and is always checked by exact `sha256` only.

At the reference path above the exact hashes match `manifest.json` and no
`NOTE` appears. The committed artifacts carry the submission host's
path-derived tokens; rebuilding them would change the hashes the maintainer
already verified, so they are left byte-exact and documented here instead.

## 8. What this runner does *not* cover

- Kernel execution / GPU runtime behavior (no NVIDIA device; out of scope).
- `ptxas`/cubin generation (the example's compile-only contract stops at
  PTX/LL).
- Non-Windows hosts: `windows.yml` is the only provisioning recipe we can
  vouch for; a Linux runner would need its own documented provisioning and
  would be a welcome independent data point.
