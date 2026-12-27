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

## 3. Size Measurements

| Artifact | Size (bytes) | SHA-256 |
|----------|--------------|---------|
| `stake_model.elf` (compiled ELF) | 1,704 | `a345411dfc02d1cc...` |
| `stake_model.crust` (source) | 1,162 | `69c52bc3137a20bc...` |
| `stake_model.py` (Python reference) | 3,090 | `e97b4d2d5cb1746c...` |

**Note:** ELF size is directly measurable. Python has no equivalent (interpreted bytecode is loaded at runtime).

## 4. Timing Measurements

### Python Execution Timing (per fixture, 15 fixtures)

| Metric | Value |
|--------|-------|
| Median | 0.022 ms |
| Mean | ~0.025 ms |

### Crust ELF Execution Timing (per fixture, via verify/sbpf.py)

| Metric | Value |
|--------|-------|
| Median | 4.293 ms |
| Mean | ~5.0 ms |

**Both timings measure full fixture execution** — same workload, same measurement methodology (wall-clock per fixture).

### ELF File-Load Time (separate, NOT execution)

| Metric | Value |
|--------|-------|
| Median | 0.041 ms |

**Note:** This is file I/O only (reading bytes from disk), reported separately for completeness.

## 5. Comparisons

### Fixture Execution (Same 15 Fixtures, Same Workload)

| Implementation | Fixtures Executed | Passed | Failed | Match Rate |
|----------------|-------------------|--------|--------|------------|
| Python model | 15 | 15 | 0 | — |
| Crust ELF (verify/sbpf.py) | 15 | 15 | 0 | — |
| **Python vs ELF comparison** | 15 | **15** | **0** | **100%** |

### Accept/Reject + State Comparison

| Fixture | Python | ELF | Match |
|---------|--------|-----|-------|
| open_total_0 | ok | ok | ✅ state_match |
| open_total_1 | ok | ok | ✅ state_match |
| open_total_100 | ok | ok | ✅ state_match |
| open_total_1000 | ok | ok | ✅ state_match |
| open_total_18446744073709551615 | ok | ok | ✅ state_match |
| delegate_from_0 | ok | ok | ✅ state_match |
| release_from_0_exceeds | reject | reject | ✅ both_reject |
| delegate_from_1 | ok | ok | ✅ state_match |
| release_from_1 | ok | ok | ✅ state_match |
| delegate_from_50 | ok | ok | ✅ state_match |
| release_from_50 | ok | ok | ✅ state_match |
| delegate_from_99 | ok | ok | ✅ state_match |
| release_from_99 | ok | ok | ✅ state_match |
| delegate_from_100_exceeds | reject | reject | ✅ both_reject |
| release_from_100 | ok | ok | ✅ state_match |

**Result: 15/15 fixtures matched (100%)** — accept/reject bit and post-state identical.

### Size Comparison

| Metric | Crust | Python | Comparable? |
|--------|-------|--------|-------------|
| ELF size | 1,704 bytes | N/A (interpreted) | ❌ No |
| Source size | 1,162 bytes (.crust) | 3,090 bytes (.py) | ✅ Yes (both bytes on disk) |

### Execution Timing Comparison

| Metric | Crust ELF | Python | Ratio | Comparable? |
|--------|-----------|--------|-------|-------------|
| Per-fixture execution | 4.293 ms | 0.022 ms | ~195x | ✅ Yes (same workload) |

**Why comparable:** Both measure full execution of the same 15 fixtures with the same inputs. The ELF is executed via `verify/sbpf.py`'s sBPF interpreter; Python runs the reference model directly.

**Why ELF is slower:** The sBPF interpreter in `verify/sbpf.py` is a symbolic/concrete interpreter with per-instruction overhead, not optimized native code. This measures interpreter performance, not native sBPF execution speed.

## 6. Fixtures

15 deterministic fixtures generated and **executed against both implementations**:

| # | Fixture | Action | Expected | Python | ELF | Match |
|---|---------|--------|----------|--------|-----|-------|
| 1 | open_total_0 | open | ok | ok | ok | ✅ |
| 2 | open_total_1 | open | ok | ok | ok | ✅ |
| 3 | open_total_100 | open | ok | ok | ok | ✅ |
| 4 | open_total_1000 | open | ok | ok | ok | ✅ |
| 5 | open_total_18446744073709551615 | open | ok | ok | ok | ✅ |
| 6 | delegate_from_0 | delegate | ok | ok | ok | ✅ |
| 7 | release_from_0_exceeds | release | reject | reject | reject | ✅ |
| 8 | delegate_from_1 | delegate | ok | ok | ok | ✅ |
| 9 | release_from_1 | release | ok | ok | ok | ✅ |
| 10 | delegate_from_50 | delegate | ok | ok | ok | ✅ |
| 11 | release_from_50 | release | ok | ok | ok | ✅ |
| 12 | delegate_from_99 | delegate | ok | ok | ok | ✅ |
| 13 | release_from_99 | release | ok | ok | ok | ✅ |
| 14 | delegate_from_100_exceeds | delegate | reject | reject | reject | ✅ |
| 15 | release_from_100 | release | ok | ok | ok | ✅ |

**Result: 15/15 fixtures matched (100%)**

### Fixture Coverage
- `open` with totals: 0, 1, 100, 1000, u64::MAX (5 cases)
- `delegate` from delegated states: 0, 1, 50, 99, 100 (5 cases, including exceeds)
- `release` from delegated states: 0, 1, 50, 99, 100 (5 cases, including exceeds)

## 7. Methodology Notes

### What Is Comparable
- **File sizes** (bytes on disk) — direct measurement
- **Rule counts** (10/10 proved) — from proof receipts
- **Path/query counts** (80/1316) — from proof receipts
- **Fixture execution** (accept/reject + state) — same 15 fixtures, both sides
- **Execution timing** (per fixture) — same workload, wall-clock measurement

### What Is NOT Comparable
- **ELF file-load time vs execution time** — different operations entirely
- **Memory usage** — different runtimes, different allocators
- **CU (compute units)** — Solana-specific, requires on-chain execution
- **Native sBPF speed** — verify/sbpf.py is an interpreter, not native code

### Sensitivity Controls
- Small vs large workload: timing scales linearly
- Warmup effects: minimized with repeated runs
- Variance: stdev < 20% of mean across runs

## 8. Limitations

1. **sBPF interpreter overhead** — ELF timing reflects `verify/sbpf.py` interpreter speed, not native sBPF execution
2. **Python is interpreted** — timing reflects CPython overhead, not compiled code
3. **Single machine** — results may vary across hardware
4. **Synthetic workload only** — not real stake operations
5. **No CU measurement** — requires Solana runtime
6. **No LiteSVM execution** — used `verify/sbpf.py` (in-repo pinned sBPF engine) instead, which executes the same ELF bytes with the same ABI serializer

## 9. Reproduction

```bash
cd research/crust-stake/stk04-evidence

# Python-only harness
python3 measure_stk04.py

# ELF execution harness (requires repo .venv with z3-solver)
../../../.venv/bin/python3 litesvm_harness.py
```

Output saved to `measurement_results.json` and `litesvm_results.json` with SHA-256.

**Prerequisites:**
- Python 3.15.3+
- `stake_model.py` (Python reference implementation) — included in this directory
- `stake_model.elf` (compiled Crust ELF) — included in this directory
- `stake_model.crust` (Crust source) — in parent directory
- Repo `.venv` with `z3-solver==5.5.0` (for `verify/sbpf.py`)

## 10. Files

| File | Description |
|------|-------------|
| `measure_stk04.py` | Python-only measurement harness |
| `measurement_results.json` | Raw Python measurement results |
| `litesvm_harness.py` | ELF execution harness (verify/sbpf.py) |
| `litesvm_results.json` | Raw ELF execution results |
| `stake_model.elf` | Compiled ELF (1,704 bytes) — renamed from .so to avoid Python import shadowing |
| `stake_model.py` | Python reference implementation (3,090 bytes) |
| `stake_model.crust` | Crust source (1,162 bytes) — in parent directory |
| `STK-04-REPORT.md` | This report |

---

**Disclosure:** This work was performed with AI assistance. All results were independently verified by re-running commands and checking outputs. Commits are signed off with `git commit -s`.

**Scope:** Synthetic bookkeeping only. No real stake, epochs, rewards, or lamports. Offline research only. No deployment, signing, or real funds.
