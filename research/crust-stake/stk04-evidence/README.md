# STK-04 Evidence: Comparable Local Compute Measurement Methodology

**Contributor:** afolabiii-apt
**Bounty:** STK-04 (#550)
**Date:** 2026-12-25
**AI Assistance:** Disclosed

## Contents

| File | Description |
|------|-------------|
| `STK-04-REPORT.md` | Full report with measurements, comparisons, and limitations |
| `measure_stk04.py` | Python-only measurement harness (sizes, Python timing, file-load) |
| `measurement_results.json` | Raw Python measurement results |
| `litesvm_harness.py` | ELF execution harness (verify/sbpf.py) — runs same 15 fixtures |
| `litesvm_results.json` | Raw ELF execution results (accept/reject + state) |
| `stake_model.elf` | Compiled ELF (1,704 bytes) |
| `stake_model.py` | Python reference implementation (3,090 bytes) |

## Quick Reproduction

```bash
cd research/crust-stake/stk04-evidence
python3 measure_stk04.py
# ELF execution (requires repo .venv with z3-solver):
../../../.venv/bin/python3 litesvm_harness.py
```

## Results Summary

| Metric | Value | Units | Notes |
|--------|-------|-------|-------|
| ELF size | 1,704 | bytes | `stake_model.elf` |
| Fixture pass rate (Python) | 15/15 | — | All fixtures executed |
| Fixture pass rate (ELF) | 15/15 | — | All fixtures executed via verify/sbpf.py |
| Match rate (Python vs ELF) | 15/15 | — | Accept/reject + state identical |
| Python timing (median) | 0.022 | ms/fixture | Execution time |
| ELF timing (median) | 4.293 | ms/fixture | Execution time via sBPF engine |
| ELF file-load time | 0.041 | ms | **File I/O only, NOT execution** |

## Key Findings

1. **All 15 fixtures match** between Python reference and compiled Crust ELF
2. **Sizes are directly comparable** — bytes on disk
3. **Execution timing is comparable** — both measure full fixture execution
4. **ELF file-load time ≠ execution time** — load measures file I/O, not computation

## Scope

Synthetic bookkeeping only. No real stake, epochs, rewards, or lamports.
Offline research only. No deployment, signing, or real funds.
