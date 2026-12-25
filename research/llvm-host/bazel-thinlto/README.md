# Bazel + hermetic_cc_toolchain distributed ThinLTO: C++ × Zig × native Crust

Stacked on #500 (`research/llvm-host/`). Research-only, Linux aarch64 host.
`compiler/`, the `crust` CLI, the sBPF path, the Lean proofs and
`verify-artifact` are **not modified**. Host binaries are **executable
evidence only**: no proof claim covers them, before or after `-O3`.

## What this adds to #500

| | #500 (`research/llvm-host/`) | this directory |
|---|---|---|
| Crust → LLVM | `lower.py`: the exact two-argument checked-add, LLVM 17 C API | `crust_llvm.py`: whole u64/bool fn subset as textual IR (see below), imports the existing frontend read-only |
| Orchestration | Make; local Bazel genrules with host tools, `--spawn_strategy=local` | Bazel 8.9.0 bzlmod, sandboxed actions, **hermetic_cc_toolchain 4.3.0** (zig c++) as the C++ toolchain, pinned LLVM 20.1.8 release repo (sha256), pinned CPython 3.12 via rules_python 2.5.2 for the Crust actions |
| ThinLTO | one in-process LLD ThinLTO link with its cache | **distributed** ThinLTO: one `ld.lld --thinlto-index-only` action, then one `clang -O3 -fthinlto-index` backend action per module; each backend declares un-imported modules via `unused_inputs_list`, so edits rerun only affected backends |
| Measurements | link-only times; 1M generated C++ lines (C++ shards dominate; 1 Crust fn, 1 Zig fn) | full Bazel wall times for clean / no-op / one-file edit **per language**, ThinLTO vs full LTO (`internalize,lto<O3>`) on the same edit, backends rerun per edit |
| Reproducibility | identical bytes across two staged paths (small fixtures, 100k shared lib) | two `bazel clean` builds → byte-identical final executables (ThinLTO and full LTO) |
| Boundary check | — | post-`-O3` check: every Crust export defined with its declared signature in the backend's post-O3 IR and as a `T` symbol in the binary |
| Cross-language inlining | — | found and fixed: Crust IR without `target-features` is **never** inlined into Zig/C++ ("conflicting attributes"); a probe rule stamps the pinned Zig's target attributes on Crust functions; afterwards the demo's Zig and C++ objects have zero calls left to Crust |

## Layout

* `crust_llvm.py` — lowering + `--header`, `--zig-externs`, `--manifest`
  (`crust/llvm-exports/v1`), `--fn-attrs-file`, `--skip-unsupported`.
* `test_crust_llvm.py`, `llvm_subset.crust` — tests (run:
  `python3 -m unittest test_crust_llvm` here).
* `MODULE.bazel`, `.bazelrc`, `.bazelversion`, `MODULE.bazel.lock`, `tools/` — workspace and rules
  (`tools/polyglot.bzl`: `crust_bc`, `zig_bc`, `cc_bitcode`, `thinlto_objs`,
  `full_lto_obj`, `crust_exports_check`, `zig_target_attrs`).
* `demo/` — C++ `main` → Zig `zig_quote` → Crust; C++ → Crust directly.
* `gen/generate.py` — synthetic cross-calling C++/Zig/Crust program (~60/25/15 %
  of lines) whose `main` exits 0 only if its checksum equals the generator's
  Python evaluation of the same program.
* `bench/bench.py`, `bench/make_receipt.py`, `bench/results/`, `receipt.json`.

## C ABI and Crust subset

`fn f(p: T, ...) -> R` → `uint32_t <prefix>f(T p, ..., R *out)`, `u64` = `uint64_t`,
`bool` = `bool`. Status: 0 ok, 1 checked overflow/underflow, 2 division by zero,
3 `trap`, 4 `assert`, 5 no value (else-less `if` fell through; interpreter
returns `None`). `*out` written only on 0.

Lowered: u64/bool literals, `U64_MAX`, `let` (incl. shadowing), `return`
anywhere, `!`, short-circuit `&&`/`||`, checked `+ - * / %`, lazily evaluated
comparison chains, `if`/`else if`/else-less `if`, `match` on u64/bool (literal,
wildcard, binding arms), intra-module calls with status propagation, `trap`,
`assert`, `muldiv`, `ceildiv` (128-bit, checked). Rejected, never approximated:
`str` values except `trap("literal")`, `never`-returning functions; policies are
skipped and listed.

Tests: determinism, strict rejection, manifest/header/externs, CLI, and a
differential run: each fixture's `.ll` passes `llvm-as`, is compiled at `-O0` and
`-O3`, linked to a generated C harness and must match `compiler/interp.py`
(status and value) on thousands of edge/random inputs across
`llvm_subset.crust`, `tests/fixtures/checked_u64.crust` (`pick` skipped: str
param) and `examples/checked-u64/margin.crust`. A deliberate miscompile (`<=` as
`ult`) fails it. Needs `CRUST_LLVM_BIN` (dir with `llvm-as`, `clang`) and
`CRUST_HOST_CC` (e.g. `zig cc`); otherwise that class skips.

## Run

```sh
cd research/llvm-host/bazel-thinlto
bazel build //:demo_thin_bin //:demo_full_bin //:demo_exports_check
bazel-bin/demo_thin_bin
python3 gen/generate.py --loc 50000 --out gen_out
bazel build //gen_out:app_thin //gen_out:app_full //gen_out:exports_check
python3 bench/bench.py --loc 50000 --out bench/results/50k.json
```

Per-machine `user.bazelrc` (untracked) is required for one setting:
hermetic_cc_toolchain's zig cache. With `--incompatible_strict_action_env` there
is no `HOME`, so the wrapper uses `/tmp/zig-cache`, which the sandbox makes
private per action, and **every link rebuilt libc++ (35–100 s)**. Fix:

```
common --repo_env=HERMETIC_CC_TOOLCHAIN_CACHE_PREFIX=/abs/zig-cache
build --sandbox_writable_path=/abs/zig-cache
```

(This sandbox also needed a proxy CA truststore via `--host_jvm_args` and a
shared `--repository_cache`; neither is committed.)

## Measurements (2 vCPU aarch64 sandbox, 7 GiB RAM, no remote cache)

"Clean" = `bazel clean` with warm repository cache and warm zig libc cache.
Edits change one line of semantics in the first function of `cpp/m0.cc`,
`zig/z0.zig` or `crust/c0.crust`; each timed build includes rebuilding that
module's bitcode. Run 10:33–10:36 EST, before another workload started on the
shared sandbox.

**59,009 LoC** (C++ 37,759 / Zig 13,650 / Crust 7,600; 76 + 31 + 19 modules, 126
ThinLTO modules incl. `main`), with Crust target attributes stamped:

| step | ThinLTO (distributed) | full LTO |
|---|---:|---:|
| clean build | 50.9 s (ThinLTO binary + exports check; 306 sandboxed actions) | +8.7 s tail on shared bitcode |
| no-op rebuild | 0.63 s | 0.66 s |
| edit C++ `m0.cc` | 3.2 s, 10/126 backends rerun | 8.2 s |
| edit Zig `z0.zig` | 12.1 s, 55/126 backends rerun | 8.4 s |
| edit Crust `c0.crust` | 18.4 s, 107/126 backends rerun | 8.6 s |
| second clean build | 53.8 s | |
| reproducibility | `app_thin` sha256 `51afeaf5…d71f` identical | `app_full` `e4ed37ff…3cf2` identical |
| binary size | 1,896,744 B | 233,648 B |
| post-O3 exports check | 950/950 Crust exports ok | |
| `main` checksum vs Python model | match (exit 0) | match (exit 0) |

Reading: ThinLTO incrementality works as designed (an edit reruns exactly the
backends importing the edited module) but on 2 cores at this size full LTO is
faster for any edit touching a widely imported module: every Zig and C++ module
calls into a few Crust modules, so a Crust edit invalidates 85 % of backends.
ThinLTO also cannot internalize symbols referenced across modules, hence the 8×
larger binary here. Full-LTO `opt` time grows with the whole program; ThinLTO
edit time grows with the importers of the edited module, so the crossover moves
with size and call-graph shape. That crossover was not measured.

Earlier data points, **without** Crust target attributes (Crust never inlined,
so not comparable): 59,009 LoC clean 44.7 s, edits C++ 2.1 s / Zig 7.5 s / Crust
11.0 s (ThinLTO) vs 7.2 / 7.5 / 7.9 s (full LTO), reproducible
(`app_thin` `bb11a162…a285`); 301,224 LoC clean ThinLTO build 181.7 s (1,530
actions). That 301k run then stopped on a full disk caused by a concurrent
workload; the 250k/1M runs with the fix were not completed (see "Not done").

**10M LoC — rough extrapolation, not measured.** Clean-build cost scaled about
linearly between the two clean points (marginal ≈0.57 ms/LoC from 59k→301k, pre-fix):
≈ 5,700 s ≈ 1.6 h for a 10M clean build on this 2-vCPU host, before inlining
overhead. Edit rebuilds depend on importer fan-out, not total size, plus a
thin-link over all modules. Treat as order of magnitude; a real 10M run needs a
multi-core host with remote cache/execution.

## Not done

* 250k and 1M runs with the target-attribute fix: the shared sandbox ran out of
  disk (a concurrent job held ~3.5 GB of the 6.3 GB root) mid-250k, and load
  average then rose to ~7 on 2 vCPUs, which would make wall times meaningless.
  `bench/bench.py` records `loadavg` per step for future runs.
* x86-64 LLVM sha256 in `tools/llvm.bzl` left empty (only aarch64 exercised).
* No hosted CI (Actions billing-locked).

## Provenance of the numbers

The measured runs used these exact rules from a sibling checkout path
(`examples/polyglot/` on a local branch off main). Relocated here, only the
`new_local_repository` path (`../../..`) and the py_library source/import paths
changed. The relocated workspace was **not** rebuilt in this sandbox: the Bazel
server was OOM-killed twice while re-extracting LLVM (the sandbox's root disk is
RAM-backed and was shared with another job). The lowering, its tests and the
Bazel entry point were re-run from this path. Receipt: `receipt.json`; sBPF
artifact hashes main-vs-branch: `bench/results/sbpf-unchanged.json` (this
directory touches no compiler code); full test suite main-vs-branch:
`bench/results/test-suite-comparison.json`.
