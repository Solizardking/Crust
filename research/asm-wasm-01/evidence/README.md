# Reproducible differential evidence

The build creates the expanded per-case logs:

- `results/native-differential.jsonl`
- `results/wasm-differential.jsonl`

Each log contains 49,272 rows (8,212 vectors across six argument permutations). The runner compares every backend result with the pinned Crust interpreter and stops on the first mismatch. The same run writes `results/differential-summary.json`.

These expanded logs are generated build outputs. They are not committed as prebuilt files and are not stored in a separate compressed archive. The build regenerates both logs from the pinned source, toolchain and deterministic vector seed.

To regenerate all evidence from the package root:

```bash
./build.sh
```

The build regenerates the native object/shared library, WebAssembly module, vector corpus, raw logs, ABI/disassembly inspections, reproducibility report and deterministic receipt. The test suite checks the complete comparison matrix and receipt hashes.
