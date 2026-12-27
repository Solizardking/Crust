# STK-04: Comparable Local Compute Measurement Methodology

**Contributor:** afolabiii-apt
**Date:** 2026-12-25
**Bounty:** STK-04 (#550) — 0.25 SOL
**AI Assistance:** Yes (disclosed per program rules)

---

## 1. Pinned Revisions

| Component | Revision |
|-----------|----------|
| Crust compiler | `70cb54b6d86a9ab56465de844a9b5a422a8e7ef7` |
| Research source (PR #546) | `cc3f569be94612eea1c139b396a7971afe18e3aa` |
| Z3 solver | 5.5.0 |
| Crust version | 0.1.0 |
| sBPF engine | `verify/sbpf.py` (in-repo, pinned) |
| ABI serializer | `verify/abi.py` (ACCOUNT_HEADER=88) |

## 2. Environment (Pinned)

```
Platform: Linux-7.3.10-300.fc45.x86_64-x86_64-with-glibc2.44
Machine: x86_64
Python: 3.15.3 (CPython)
Host hash: 812628b804adc465
```

## 3. Pinned Artifact Verification

Both harnesses verify SHA-256 at startup and abort on drift:

| Artifact | Size (bytes) | SHA-256 |
|----------|--------------|---------|
| `stake_model.elf` (compiled ELF) | 1,704 | `a345411dfc02d1cc5db6bcab27114fe87e3085a061e05314cd90a3c7a5ffe952` |
| `stake_model.crust` (source) | 1,162 | `69c52bc3137a20bc1f7f1ae5ac92217f13857307c5e27ec6919c1ef4c7e322e4` |
| `stake_model.py` (Python reference) | 3,090+ | `6f7456305c0f0c52ec79129e4f88425de8f5e6c60223ef231b5a6006bbf5e9f3` |

**Note:** ELF size is directly measurable. Python has no equivalent (interpreted bytecode is loaded at runtime).

## 4. Fixtures

**19 deterministic fixtures**, generated once in `stake_model.generate_fixtures()` and imported by **both** harnesses — byte-for-byte identical inputs on the Python and ELF sides (shared `OWNER_INT` account key).

Coverage of every `require` in `stake_model.crust`:

| # | Fixture | Action | Expected | Python | ELF | Match |
|---|---------|--------|----------|--------|-----|-------|
| 1 | open_total_0 | open | ok | ok | ok | ✅ |
| 2 | open_total_1 | open | ok | ok | ok | ✅ |
| 3 | open_total_100 | open | ok | ok | ok | ✅ |
| 4 | open_total_1000 | open | ok | ok | ok | ✅ |
| 5 | open_total_18446744073709551615 | open | ok | ok | ok | ✅ |
| 6 | delegate_from_0 | delegate | ok | ok | ok | ✅ |
| 7 | release_from_0_exceeds | release | reject 6005 | 6005 | 6005 | ✅ |
| 8 | delegate_from_1 | delegate | ok | ok | ok | ✅ |
| 9 | release_from_1 | release | ok | ok | ok | ✅ |
| 10 | delegate_from_50 | delegate | ok | ok | ok | ✅ |
| 11 | release_from_50 | release | ok | ok | ok | ✅ |
| 12 | delegate_from_99 | delegate | ok | ok | ok | ✅ |
| 13 | release_from_99 | release | ok | ok | ok | ✅ |
| 14 | delegate_from_100_exceeds | delegate | reject 6002 | 6002 | 6002 | ✅ |
| 15 | release_from_100 | release | ok | ok | ok | ✅ |
| 16 | delegate_owner_mismatch | delegate | reject 6000 | 6000 | 6000 | ✅ |
| 17 | release_owner_mismatch | release | reject 6003 | 6003 | 6003 | ✅ |
| 18 | delegate_units_zero | delegate | reject 6001 | 6001 | 6001 | ✅ |
| 19 | release_units_zero | release | reject 6004 | 6004 | 6004 | ✅ |

**Result: 19/19 fixtures matched (100%)** — accept/reject bit, require error code, and post-state all identical. On the six rejections the post-state is compared too: a `require` fires before any write, so both sides must leave the record byte-for-byte unchanged (`both_reject(600X)+state_unchanged`).

### Error-path coverage (6/6)

| Code | require | Fixture |
|------|---------|---------|
| 6000 | delegate `owner == record.owner` | `delegate_owner_mismatch` |
| 6001 | delegate `units > 0` | `delegate_units_zero` |
| 6002 | delegate `units <= total - delegated` | `delegate_from_100_exceeds` |
| 6003 | release `owner == record.owner` | `release_owner_mismatch` |
| 6004 | release `units > 0` | `release_units_zero` |
| 6005 | release `units <= delegated` | `release_from_0_exceeds` |

## 5. Timing Measurements

### Methodology

Both sides use the **same method**: `3 warmup + 5 iterations per fixture`, 19 fixtures → **n=95 samples** per implementation. Wall-clock (`time.perf_counter`), median and mean reported. This is execution timing only.

### Python vs ELF Execution (same fixtures, same method)

| Metric | Python reference | Crust ELF (verify/sbpf.py) |
|--------|------------------|----------------------------|
| Median | 0.017 ms | 4.129 ms |
| Mean | 0.017 ms | 4.550 ms |
| Stdev | 0.006 ms | 1.255 ms |
| Samples | 95 | 95 |

**Ratio (median): ~242x** — the ELF runs on `verify/sbpf.py`'s symbolic/concrete interpreter, which has per-instruction overhead; this is interpreter speed, not native sBPF. (Wall-clock varies per run; the committed `elf_results.json` is the receipt of record.)

### Python Workload Timing (from `measure_stk04.py`)

| Workload | Median | Ops/sec |
|----------|--------|---------|
| Small (100 ops/iter, 100 iters, 20 warmup) | 0.238 ms | ~414K |
| Large (1000 ops/iter, 50 iters, 10 warmup) | 2.972 ms | ~284K |

### ELF File-Load Time (separate, NOT execution)

| Metric | Value |
|--------|-------|
| Median | 0.044 ms |

**Note:** file I/O only (reading bytes from disk), reported separately for completeness.

## 6. Comparisons

### What Is Comparable

- **File sizes** (bytes on disk) — direct measurement
- **Fixture outcomes** — accept/reject, error code, post-state (identical inputs); rejections additionally assert post-state unchanged
- **Execution timing** — same fixtures, same warmup/iteration method
- **Rule counts** (10/10 proved), **path/query counts** (80/1316) — from proof receipts

### What Is NOT Comparable

- **ELF file-load time vs execution time** — different operations entirely
- **Memory usage** — different runtimes, allocators
- **CU (compute units)** — Solana-specific, needs on-chain execution
- **Native sBPF speed** — `verify/sbpf.py` is an interpreter, not native code
- **Python workload timing (100/1000 ops) vs ELF per-fixture** — different workloads; only the per-fixture rows above are like-for-like

## 7. Limitations

1. **sBPF interpreter overhead** — ELF timing reflects `verify/sbpf.py` interpreter speed, not native sBPF execution
2. **Python is interpreted** — timing reflects CPython overhead, not compiled code
3. **Single machine** — results vary across hardware
4. **Synthetic workload only** — not real stake operations
5. **No CU measurement** — requires Solana runtime
6. **No LiteSVM execution** — the pinned local VM is `verify/sbpf.py` (in-repo) with `verify/abi.py` serialization; it executes the same ELF bytes but is not the Solana runtime
7. **Timing samples are local wall-clock** — n=95 per side, stdev reported; not a benchmark suite

## 8. Reproduction

```bash
cd research/crust-stake/stk04-evidence

# Python-side harness (stdlib only)
python3 measure_stk04.py

# ELF execution harness (requires repo .venv with z3-solver)
../../../.venv/bin/python3 elf_harness.py
```

Each script prints a **Results SHA-256** of the receipt it writes:
`measurement_results.json` and `elf_results.json`.

`measure_stk04.py` exits **nonzero** if a required artifact is missing, a
pinned hash drifts, or any fixture check fails (each path verified by fault
injection). Exact Z3 and interpreter replay transcripts are in
[`REPLAY-REPORT.md`](REPLAY-REPORT.md).

**Prerequisites:**
- Python 3.15.3+
- `stake_model.py` (Python reference + shared fixtures) — this directory
- `stake_model.elf` (compiled Crust ELF) — this directory
- `stake_model.crust` (Crust source) — parent directory
- Repo `.venv` with `z3-solver==5.5.0` (for `verify/sbpf.py`)

## 9. Files

| File | Description |
|------|-------------|
| `measure_stk04.py` | Python-side harness (sizes, timing, file-load) |
| `measurement_results.json` | Raw Python measurement receipt |
| `elf_harness.py` | ELF execution harness (verify/sbpf.py) |
| `elf_results.json` | Raw ELF execution receipt (error codes + state) |
| `stake_model.elf` | Compiled ELF (1,704 bytes) — renamed from .so to avoid Python import shadowing |
| `stake_model.py` | Python reference + shared 19-fixture set |
| `stake_model.crust` | Crust source (1,162 bytes) — parent directory |
| `STK-04-REPORT.md` | This report |
| `REPLAY-REPORT.md` | Pinned Z3 + interpreter replay, verbatim outputs, exit-code checks |

---

**Disclosure:** This work was performed with AI assistance. All results were independently verified by re-running commands and checking outputs. Commits are signed off with `git commit -s`.

**Scope:** Synthetic bookkeeping only. No real stake, epochs, rewards, or lamports. Offline research only. No deployment, signing, or real funds.
