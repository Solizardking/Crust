# ASM-WASM-01 - technical report

## Objective

Independently replay the exact pinned checked-debit function through the Crust interpreter, a native x86-64 scalar backend, and a pure WebAssembly backend. The experiment is intentionally scoped to a single typed function and is not presented as a general compiler backend.

## Immutable source provenance

- Repository: `Solizardking/Crust`
- Commit: `c6cca119e4ade44472b2cafcabd8febe999e191e`
- Source: `native/examples/checked_debit.crust`
- Source Git blob SHA-1: `7859ef5d75ea933b4526c7547540d24bd22b00d1`
- Upstream interpreter blob SHA-1: `b7b3c320122086ef3dc4657d20cb04bcafe117a7`
- Upstream AST nodes blob SHA-1: `9ade824d1138e57298209146d4266505f92364ee`

The local copy of `reference/interp.py` and `reference/ast_nodes.py` is byte-for-byte checked against the pinned Git blob identifiers. The local pinned source is likewise hash-checked.

## Architecture and ABI

The source-level operation is `checked_debit(balance: u64, amount: u64, expected: u64) -> bool`. The narrow parser adapter accepts only this function name, three named `u64` parameters in any of the six orders, a `bool` return type, and the exact `if balance < amount { false } else { balance - amount == expected }` body. Any additional declaration, different type, changed operator or unsupported body shape fails closed.

The adapter creates the corresponding upstream Crust AST (`If`, `Compare`, `BinOp`, `Ident`, `BoolLit`, `Block`, `FnDecl`, and `Module`). The pinned upstream interpreter then evaluates the AST. This keeps the reference evaluator upstream while making the parser/type-checker limitation explicit.

The native shared library is built from the hand-written scalar assembly in `native/checked_debit_x86_64.S`; it is ELF64 x86-64 under the System V AMD64 ABI. It exports six functions, one per parameter permutation, and has no undefined dynamic symbols. The WebAssembly module is compiled from the direct C translation in `wasm/checked_debit.c`; it uses `i64` parameters and an `i32` boolean result, exports six functions plus memory, and has zero imports. There is no ARM64 backend in this package.

## Verification results

- 20 explicit boundary vectors.
- 8,192 deterministic pseudo-random vectors generated with a fixed seed.
- 8,212 total input vectors.
- Six parameter permutations.
- 49,272 native comparisons against the pinned interpreter: zero mismatches.
- 49,272 WebAssembly comparisons against the pinned interpreter: zero mismatches.
- 98,544 total backend comparisons: zero mismatches.
- Seven source mutations / unsupported shapes rejected by the parser adapter.
- Four invalid `u64` test values rejected by the reference harness guard.
- Native disassembly includes an unsigned-borrow branch (`jb`); WASM disassembly includes `i64.lt_u` for the source-level underflow guard.
- Two independent clean builds produced identical hashes for the compared artifacts, deterministic input vectors, raw logs, summary, toolchain validation, inspection and disassembly outputs.
- The receipt records SHA-256 digests for the deliverable files and is rechecked by the test suite.

Run `cd research/asm-wasm-01 && ./build.sh` from the repository root. The build regenerates `results/native-differential.jsonl` and `results/wasm-differential.jsonl` (49,272 rows each), the vector corpus, ABI/disassembly inspections, summaries, reproducibility report, deterministic receipt, and test log. The raw logs are generated outputs; they are not committed as prebuilt files.

## Toolchain

The build is locked to the exact executable versions and SHA-256 hashes in `scripts/toolchain-lock.json`: Python 3.13.5, Clang/LLD 17.0.6 (Debian Trixie LLVM packages `1:17.0.6-22+b2`; includes the WebAssembly 32/64-bit targets), Node.js 22.16.0, LLVM objdump 17.0.6, GNU Binutils 2.44 (`objdump`, `nm`, `readelf`), and Bash 5.2.37. Exact SHA-256 values are checked before any artifact is built. The lock is environment-specific to Linux x86-64. A different platform or executable binary is rejected instead of silently changing the toolchain.

## Limitations and non-claims

1. This is not the general Crust parser or type checker. The adapters support only one pinned syntax tree and fail closed for other source.
2. The native backend is x86-64 only. No ARM64 build or result is claimed.
3. Differential testing over a finite corpus is not an exhaustive proof for all possible `u64` triples.
4. No formal correspondence proof to a Lean model or proof of compiler correctness is claimed.
5. The source operation is a local pure function. No chain, RPC, network, wallet, keys, signing, deployment, transaction, account state or live funds are involved.
6. The low-level ABI accepts values representable as `u64`. The four invalid-value rejections are performed by the Python reference harness guard; they are not claims about runtime validation inside the native or WASM ABI.
7. No production-readiness, general compiler support, performance superiority or security certification is claimed.

## AI assistance

AI assistance was used to help construct and review this bounded experiment, tests, documentation and evidence packaging. The source pins, toolchain checks, build outputs, and differential results are recorded so reviewers can reproduce the experiment independently.
