# ASM-WASM-01 — checked-debit portability replay

This package contains a deliberately narrow, reproducible comparison of the pinned Crust `checked_debit` example against two offline backends: a hand-written x86-64 System V AMD64 scalar assembly shared library and an import-free WebAssembly module compiled from a narrow C translation.

## Reproduce

Requirements are the exact executables and versions listed in `scripts/toolchain-lock.json`. The lock also pins SHA-256 digests of those executables. Run from the package root:

```bash
./build.sh
```

The script verifies the toolchain, rebuilds native and WASM artifacts, runs differential tests against the pinned Crust interpreter, performs two additional clean builds for reproducibility comparison, creates a deterministic receipt, runs the 9-test suite, and verifies the receipt hashes.

## Tested scope

- Exact source pin: Crust commit `c6cca119e4ade44472b2cafcabd8febe999e191e`.
- 20 hand-selected boundary vectors plus 8,192 deterministic pseudo-random `u64` vectors.
- All six permutations of `(balance, amount, expected)` across the function ABI.
- 49,272 native-vs-interpreter comparisons and 49,272 WASM-vs-interpreter comparisons.
- Fail-closed rejection of seven altered/unsupported source shapes.
- Reference-call guard rejects wrong-type and out-of-range `u64` values before invoking the interpreter.

## Important implementation boundary

The general Crust parser and type checker are **not** included. `reference/parser.py` and `reference/typecheck.py` are narrow, fail-closed adapters that accept only this one pinned checked-debit syntax and build the corresponding AST nodes. `reference/interp.py` and `reference/ast_nodes.py` are byte-for-byte copies of their pinned upstream blobs; the upstream interpreter evaluates the AST.

The native backend is x86-64 System V AMD64 only. No ARM64 binary or cross-compiled ARM64 artifact is included. The WASM module takes `i64` arguments and returns an `i32` boolean, with zero imports and an exported memory.

## What this does not establish

This is a bounded differential experiment, not a formal proof for all `u64` inputs, not a proof of refinement against a Lean model, not a general Crust compiler/backend, not a production-ready runtime, and not evidence of on-chain execution. No chain, RPC, wallet, key, signing, network, deployment, or live-funds operation is used. The ABI-level backends receive `u64` arguments; out-of-range rejection belongs to the reference harness guard, not the compiled backend ABI.

See `docs/REPORT.md`, `SOURCE-PINS.json`, `scripts/toolchain-lock.json`, and `results/` for the evidence and limitations.
