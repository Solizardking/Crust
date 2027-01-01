# CUDA-03: Reproducible PTX artifact provenance (`affine_i32`)

**Bounty:** CUDA-03 — issue [#365](https://github.com/Solizardking/Crust/issues/365) (0.25 SOL or USDC equivalent, deadline 2027-01-06)
**Contributor:** [@0xlawal](https://github.com/0xlawal)
**Upstream project:** [Solizardking/cuda-Crust](https://github.com/Solizardking/cuda-Crust) @ `42786cc8aaf83bbaa2dafc9eedb1a82eb366f88e`
**AI assistance:** disclosed per issue #365 (prepared with an OpenCode agent under the contributor's supervision; all builds and controls executed locally on the contributor's machine).

## What this is

Evidence package for a minimal benign CUDA Rust kernel built **twice from clean
checkouts** at the pinned cuda-Crust revision, proving the emitted PTX/LL
artifacts are byte-identical, with negative controls that the verifier rejects.

The kernel (`src/main.rs`):

```rust
const SCALE: i32 = 3;
const OFFSET: i32 = 7;
// out[i] = in[i].wrapping_mul(SCALE).wrapping_add(OFFSET)
```

No allocation, no atomics, no I/O. `main()` never launches the kernel
(device compile-only), so it runs on GPU-less hosts.

> **Note on repo layout:** the canonical home of this example is
> `cuda-oxide/crates/rustc-codegen-cuda/examples/affine_i32/` in
> `Solizardking/cuda-Crust` (see PR
> [cuda-Crust#5](https://github.com/Solizardking/cuda-Crust/pull/5)).
> This Crust-repo copy is the self-contained evidence package: source,
> artifacts, manifest, verifier, and raw build/control records.

## Layout

| Path | What |
|---|---|
| `src/main.rs` | original kernel + compile-only host `main()` |
| `Cargo.toml`, `Cargo.lock` | crate manifest; lock is a byte-copy of `vecadd`'s (same dep set) |
| `affine_i32.ptx` / `.ll` / `.opt.ll` | the pipeline outputs being proven (2067 / 6135 / 4386 bytes) |
| `manifest.json` | machine-readable pins: revision, toolchain, flags, hashes, arch, comparison verdict |
| `verify-artifact.ps1` | self-contained verifier (git + PowerShell only), exit 0 = PASS / 1 = REJECT / 2 = INCOMPLETE |
| `RUNNER.md` | **openly documented compatible runner**: provisioning, pins, steps |
| `reproduce.ps1` | automated runner: two clean builds + raw byte comparison + verifier |
| `PROVENANCE.md` | full report: pins table, two-build method, controls, limitations, AI disclosure |
| `evidence/` | raw records: env pins, both build logs + source hashes, byte comparison, 8 control transcripts, repo-gate outputs |

## Headline results

- **Two clean builds**, separate empty `CARGO_TARGET_DIR`, `CARGO_INCREMENTAL=0`,
  both exit 0, source tree hash stable across both (`9fa91aed…d8ef413`).
- **Raw byte comparison first** (no normalization): `ALL_ARTIFACTS_BYTE_IDENTICAL`
  - `affine_i32.ptx` `b140c0f148e11db05dba8ff4bdeccfb97caafdafeaa6b06a54c6e4e334817f55`
  - `affine_i32.ll` `66e76177425cb5c72f156895014ed6b5d2b9d09a3d90c188fd6d247a9c3f4987`
  - `affine_i32.opt.ll` `cf23ff9f004c2ba85913284e42509d53df7c46df5dcc781e02f85b1d411dca42`
- **8 negative controls, all as-expected** (`evidence/controls/summary.tsv`,
  unexpected=0): changed constant → REJECT, `--arch sm_80` → REJECT,
  hand-edited PTX → REJECT; every restore → PASS.
- **Runtime: NOT RUN** — host has an Intel UHD 620 only, no NVIDIA GPU.
  Bounty terms are offline/synthetic only; device compilation is proven,
  kernel execution is explicitly out of scope.

## Verify

```powershell
# From a clean cuda-Crust checkout at 42786cc8aaf83bbaa2dafc9eedb1a82eb366f88e:
cd cuda-oxide/crates/rustc-codegen-cuda/examples/affine_i32
powershell -File verify-artifact.ps1    # exit 0 = PASS, 1 = REJECT, 2 = INCOMPLETE
```

The verifier binds four claims: pinned revision in git history, source-tree
SHA-256, artifact SHA-256s, and the PTX `.target`/`.version`/`mad` line.
`evidence/controls/` shows it rejecting each mutation.

Exit codes: **0** every check ran and passed · **1** an applicable check
failed · **2** INCOMPLETE — the artifact/PTX checks passed but the git-bound
checks (revision, source tree) cannot run in this checkout: the package is
being verified *in place* in `Solizardking/Crust` (copy it into a cuda-Crust
checkout per `RUNNER.md` §2) or the clone is shallow (re-clone without
`--depth`). Exit 2 means "not disproved, not yet fully checked" — never a
false REJECT.

## Runner — reproduce it on your own host

`RUNNER.md` is the openly documented compatible runner: SHA-256-pinned
provisioning (CUDA 13.3.1 redist, LLVM 23.1.6, libffi 3.8.2 — the same recipe
as `.github/workflows/windows.yml`), the exact environment, and the toolchain
install. `reproduce.ps1` automates it:

```powershell
# package placed at cuda-oxide/crates/rustc-codegen-cuda/examples/affine_i32
powershell -File reproduce.ps1 -DepsRoot C:\cuda-oxide-ci-deps
# exit 0 = PASS (two clean builds, byte-identical, hashes match manifest,
#               verify-artifact.ps1 VERDICT: PASS)
```

**Status:** no third-party independent reproduction has been performed yet.
The submitted evidence is two clean builds on one host; this runner exists so
a second party can reproduce it. Until someone runs it and reports results, no
claim of independent reproducibility is made.

## Limitations

- No kernel execution (no NVIDIA device on this host).
- Single host: Windows 11 x86_64 only; determinism claim is scoped to the
  pinned revision + pinned toolchain + pinned flags in `manifest.json`.
- No independent third-party reproduction yet (enabled by `RUNNER.md` /
  `reproduce.ps1`).
- `ptxas`/cubin not produced (pipeline stops at PTX/LL by design).
- **Path-dependent tokens in the LL artifacts:** line 1 of `affine_i32.opt.ll`
  is the `ModuleID` record and embeds the absolute build path, and rustc
  embeds path-derived crate-disambiguator hashes (`Cs<alnum>_`) in mangled
  symbol names of both `.ll` files — so the committed copies carry the
  submission host's path. A rebuild at another checkout path differs in
  exactly those tokens and nothing else; `reproduce.ps1` diagnoses it and
  `verify-artifact.ps1` falls back to `sha256_normalized` in `manifest.json`
  only when the exact `sha256` mismatches — any other byte difference is a
  REJECT. `affine_i32.ptx` is path-independent and always hash-exact
  (`RUNNER.md` §7).

## Reproducibility & pins

Full tool hashes (rustc 1.99.1, MSVC 19.44, WinSDK 10.0.26100.0, LLVM 23.1.6,
CUDA 13.3, libffi 3.8.2, cargo-oxide 0.5.0, backend DLL) are in
`evidence/env/env-pins.txt` and summarized in `PROVENANCE.md` §2.
