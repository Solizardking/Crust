# Pull request preview — ASM-WASM-01

**Target:** `Solizardking/Crust`
**Source branch:** `wondxpt/Crust:submission/asm-wasm-01-20270101`
**Base branch:** `main`
**Mode:** Draft; public on GitHub.
**Issue:** `Refs #1421` (does not auto-close the research issue)

## Title

`ASM-WASM-01: add checked-debit x86-64 and import-free WASM replay`

## Change

Adds a bounded, reproducible portability replay for the checked-debit source pinned at Crust commit `c6cca119e4ade44472b2cafcabd8febe999e191e`.

- Six-variant x86-64 System V AMD64 scalar assembly backend.
- Pure WebAssembly backend with zero imports and six function exports plus memory.
- Byte-for-byte pinned Crust interpreter and AST nodes as reference evaluator.
- Narrow fail-closed source adapter; it is not a general Crust parser or type checker.
- Deterministic boundary and pseudo-random test vectors, all six argument permutations, raw per-case logs and SHA-256 receipt.
- Reproducible build script with pinned toolchain versions and executable hashes.

## Verification

- 8,212 input vectors (20 fixed boundary cases plus 8,192 deterministic pseudo-random cases).
- 49,272 native-vs-interpreter and 49,272 WASM-vs-interpreter comparisons; zero mismatches across 98,544 comparisons.
- Seven unsupported source mutations rejected fail-closed.
- Four invalid `u64` values rejected by the Python reference-call guard, not the compiled ABI.
- Native ELF64 x86-64 artifact: six expected dynamic exports, no undefined dynamic symbols, unsigned-borrow branch visible in disassembly.
- WebAssembly: zero imports, six function exports plus memory, unsigned comparison visible in disassembly.
- Two clean builds generated identical hashes for 11 compared outputs.
- Local test suite: 9/9 passed; deterministic receipt verified 43 deliverable-file hashes. The build regenerates binaries, expanded JSONL logs, vectors, summaries and receipt from source.

## Limitations

This is finite differential testing, not a formal proof for every `u64` input, a Lean correspondence proof, a general Crust backend or a production-readiness/chain-execution claim. Native support is x86-64 only; no ARM64 result is claimed. The native/WASM ABI accepts values representable as `u64`; range/type rejection tests apply to the Python reference harness guard. No RPC, network, wallet, keys, signing, deployment, transactions or live funds are involved.

AI assistance is disclosed in `docs/AI-DISCLOSURE.md`. No independent human review is claimed.

DCO: delivery commit includes `Signed-off-by: Abbas Shiri <saeedshiri11@gmail.com>`. The contributor confirms the repository PR-template sign-off items, including the right to submit the contribution under Apache 2.0.

Refs #1421.

**Visibility:** a Draft PR, branch, commits, changed files and discussion are public. This is the same contribution route used for prior Crust PRs, not a private submission channel.
