# Independent validation record — ASM-WASM-01

Date: 2027-01-01  
Tested PR head: `14f1c73eb38f3e5b15e255b288d104e70670a74b`  
Repository: `Solizardking/Crust`  
Scope: independent local checks only; this record is not hosted-CI output or maintainer approval.

## Results

| Check | Result |
|---|---:|
| Pinned source and upstream reference-file hashes | PASS |
| Six parameter-order permutations | PASS |
| Deterministic vector generation | PASS — 8,212 vectors |
| Seven unsupported source mutations rejected | PASS |
| Four out-of-range/type-invalid reference-call inputs rejected by the Python guard | PASS |
| Native x86-64 differential run | PASS — 49,272 comparisons, 0 mismatches |
| Native ELF/export/undefined-symbol/disassembly inspection | PASS |
| Independent WASM semantic-equivalent runtime run | PASS — 49,272 comparisons, 0 mismatches |
| Official pinned-toolchain `./build.sh` | NOT RUN |
| Maintainer's fresh replay | PENDING |

### Parser and reference checks

Five focused tests from `tests/test_asm_wasm_01.py` passed:
- `test_01_pinned_source_and_upstream_reference_files`
- `test_02_all_six_signature_permutations`
- `test_03_vector_set_is_fixed_and_reproducible`
- `test_04_unsupported_source_mutations_fail_closed`
- `test_05_reference_guard_rejects_invalid_u64_values`

The deterministic vector set contains 20 fixed boundary vectors and 8,192 seeded pseudo-random `u64` vectors. Each of the six parameter permutations was checked.

### Native x86-64

The submitted `native/checked_debit_x86_64.S` was assembled and linked in a separate Linux x86-64 Docker container using GCC. The resulting shared object was ELF64, exposed exactly the six expected `checked_debit_*` symbols, had no undefined dynamic symbols, and its disassembly showed the unsigned-borrow `jb` branch.

The compiled native functions were compared with the pinned Crust interpreter over all 8,212 vectors and all six parameter permutations: **49,272 comparisons, zero mismatches**.

This independent check used the container's GCC, not the exact Clang/LLD binaries and hashes declared in `scripts/toolchain-lock.json`.

### WebAssembly semantic-equivalent check

A small standalone WAT module implementing the checked-debit semantics represented in `wasm/checked_debit.c` was assembled with Wasmtime 51.0.0 and exercised through Node's WebAssembly runtime. The module had zero imports, six expected function exports and an exported memory. Its unsigned comparison used `i64.lt_u`.

The six functions were compared with the pinned Crust interpreter over the same 8,212 vectors: **49,272 comparisons, zero mismatches**.

**Important qualification:** this was an independent WAT semantic-equivalent test. It was not a compilation of the submitted C file using the pinned Clang/wasm-ld toolchain, and it must not be represented as the official C-to-WASM build.

## Not verified by this run

- The complete `research/asm-wasm-01/build.sh` was not run with the exact pinned nine-tool toolchain and hashes.
- The full package test suite that consumes generated native/WASM artifacts, generated differential JSONL files, reproducibility output and the deterministic receipt was not rerun on this final PR head.
- The two-clean-build reproducibility comparison and receipt verification were not rerun on this final PR head.
- ARM64 was not tested.
- The independent maintainer replay of all 98,544 backend comparisons remains pending.
- GitHub-hosted Actions checks remain unavailable due to the repository/account billing restriction; no hosted-CI pass is claimed.

These results are scoped evidence for the checks listed above. They are not a formal proof, a general Crust backend claim, production qualification, or independent maintainer sign-off.
