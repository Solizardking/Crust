# STK-04 Evidence: Comparable Local Compute Measurement Methodology

**Contributor:** afolabiii-apt
**Bounty:** STK-04 (#550)
**Date:** 2026-12-25
**AI Assistance:** Disclosed

## Contents

| File | Description |
|------|-------------|
| `STK-04-REPORT.md` | Full report with measurements, comparisons, and limitations |
| `REPLAY-REPORT.md` | Pinned Z3 + interpreter replay, verbatim outputs and exit-code checks |
| `measure_stk04.py` | Python-side harness (sizes, Python timing, file-load) — exits nonzero on missing artifact / hash drift / failed fixture |
| `measurement_results.json` | Raw Python measurement receipt |
| `elf_harness.py` | ELF execution harness (verify/sbpf.py) — runs the same 19 fixtures |
| `elf_results.json` | Raw ELF execution receipt (accept/reject + error code + post-state) |
| `stake_model.elf` | Compiled ELF (1,704 bytes) |
| `stake_model.py` | Python reference implementation + shared fixture set |

## Quick Reproduction

```bash
cd research/crust-stake/stk04-evidence
python3 measure_stk04.py
# ELF execution (requires repo .venv with z3-solver):
../../../.venv/bin/python3 elf_harness.py
```

Both harnesses verify pinned SHA-256 hashes at startup and abort on drift.
`measure_stk04.py` returns exit code 1 if any required artifact is missing, a
pinned hash drifts, or a fixture check fails.

For the verbatim Z3 proof replay, interpreter replay, and exit-code fault
injection, see [`REPLAY-REPORT.md`](REPLAY-REPORT.md).

## Results Summary

| Metric | Value | Units | Notes |
|--------|-------|-------|-------|
| ELF size | 1,704 | bytes | `stake_model.elf` |
| Fixtures | 19 | — | Shared set from `stake_model.py` |
| Match rate (Python vs ELF) | 19/19 | — | Accept/reject + **error code** + post-state |
| Error paths covered | 6/6 | — | require codes 6000–6005; rejections also verify **post-state unchanged** |
| Python timing (median) | 0.017 | ms/fixture | 3 warmup + 5 iterations, n=95 |
| ELF timing (median) | 4.129 | ms/fixture | 3 warmup + 5 iterations, n=95 |
| ELF file-load time | 0.044 | ms | **File I/O only, NOT execution** |

## Key Findings

1. **All 19 fixtures match** — accept/reject, require error code (6000–6005), and post-state identical; on the 6 rejections the post-state is verified **unchanged** (require fires before any write)
2. **Sizes are directly comparable** — bytes on disk
3. **Execution timing is comparable** — same fixtures, same warmup/iteration method both sides
4. **ELF file-load time ≠ execution time** — load measures file I/O, not computation
5. **`measure_stk04.py` exits nonzero** if a required artifact is missing, a pinned hash drifts, or any fixture check fails (verified by fault injection — see `REPLAY-REPORT.md`)

## Scope

Synthetic bookkeeping only. No real stake, epochs, rewards, or lamports.
Offline research only. No deployment, signing, or real funds.
