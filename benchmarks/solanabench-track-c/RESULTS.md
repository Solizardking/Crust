# Results · Mycelium SolanaBench v0.1.0

## Table C · Matched expressions

All 48 synthetic workloads, 10,000 valid inputs each. Lower compute units (CU) are better. Each row passed **480,000/480,000 valid cases** and returned an explicit custom error on **672/672 invalid cases**. The four shared implementations gave identical results in both five-way runs. We show Lean's two profiles separately.

| Configuration | Mean CU | Workload wins | Input wins | CU vs Anza Rust | Mean ELF bytes |
|---|---:|---:|---:|---:|---:|
| Crust | **35.6982** | **47** | 470,000 | −19.37% | 553.8 |
| Rootbit | 38.8269 | **1** | 10,000 | −12.31% | 551.5 |
| Lean default | 39.4398 | 0 | 0 | −10.92% | 929.3 |
| Lean `--certify` | 41.4987 | 0 | 0 | −6.27% | 946.0 |
| Anza Rust | 44.2760 | 0 | 0 | baseline | 596.2 |
| Rattlec | 63.5442 | 0 | 0 | +43.52% | 2,602.0 |

[Per-workload CU and ELF sizes](receipts/track-c.csv) · [Default run](receipts/matched_five_48_default.json) · [Certify run](receipts/matched_five_48_certify.json) · [Methodology](METHODOLOGY.md)

Crust used 17,135,145 CU across the valid cases. Optimized Anza Rust used 21,252,503. The 19.37% difference applies to these complete programs in LiteSVM. It includes input validation and ABI handling. It says nothing about wall-clock speed or a production application's cost.

Lean's `--certify` build used fewer CU than Anza Rust on 44 workload means, tied on `remainder`, `slot_in_epoch` and `padded_bytes`, and used one more CU on `residual`. Default Lean used fewer on all 48. Only the former set of binaries went through the separate kernel checks. [Proof scope](METHODOLOGY.md#what-lean-checked)

## Why one win changed

Our agent started from Mycelium's [answer checker](https://github.com/useMycelium/mycelium-benchmarks/blob/d02fb48c52324bcb1117da4df01ad3aaf433ea6c/benchmarks/solana/run.mjs#L20). During review we compared the resulting programs with the [source generator](https://github.com/useMycelium/mycelium-benchmarks/blob/d02fb48c52324bcb1117da4df01ad3aaf433ea6c/benchmarks/solana/build.py#L21). The checker asks what answer to expect. The generator decides what expression the compiler sees.

On `residual`, both expressions return the integer remainder. All 10,000 valid answers agreed. The published Rootbit binary stayed fixed.

| Crust source at `566109af` | Crust CU | Rootbit CU | Winner |
|---|---:|---:|---|
| [First pass](implementations/crust-oracle/src/residual.crust) · `x % y` | 34 | 37 | Crust |
| [Matched](implementations/crust-matched/src/residual.crust) · `x - (x / y) * y` | 38 | 37 | Rootbit |

Across the suite the audit identified 12 algebraic differences as well as changes in branch direction. With the compiler pin fixed, matching the generated formulas raised Crust's mean by 0.1667 CU. The seven changes below account for all 80,000 additional CU. These are source changes at one compiler revision.

| Workload | First pass | Matched | CU change per valid call |
|---|---:|---:|---:|
| squared_difference | 37 | 42 | +5 |
| residual | 34 | 38 | +4 |
| interest | 36 | 37 | +1 |
| update_mask | 36 | 37 | +1 |
| fee_ceil | 37 | 36 | −1 |
| priority_fee | 37 | 36 | −1 |
| padded_bytes | 37 | 36 | −1 |

**Crust's own run is a separate question.** The author [reported 35.4691 CU](https://github.com/Solizardking/Crust/pull/773#issuecomment-8100352464). We measured 0tx's programs on `566109af`. The original workload sources or generator were unavailable to us. We cannot attribute the difference to an optimization, a regression or an error. For [Track C](https://github.com/Solizardking/Crust/issues/793), the first 12 matched workloads average 34.6667 CU for Crust and 37.7500 for Rootbit. Our first pass gave Crust 34.5833. Only `update_mask` changed CU in that subset.

## Historical track

We kept the original sources to make the audit reproducible. Use these receipts only to study expression sensitivity.

- [Table A · four implementations](receipts/oracle_four_48.json) covers all 48 workloads. Crust averaged 35.5316 CU and led all 48 under our first formulation.
- Table B covers only the 46 workloads that the historical Lean programs compiled. See [default](receipts/oracle_five_46_default.json) and [certify](receipts/oracle_five_46_certify.json). At the pin, `UInt64.complement` prevents `select_bits` and `update_mask` from compiling. The historical `low12` kernel proof fails on the modulo form. The matched expression uses a mask and [passes](receipts/lean-checks.txt). The historical workaround file is excluded from every score.
- All 48 matched programs compile in both Lean profiles. All 48 matched formula theorems and 48 matched `CertifiedElf` checks passed. Scope and assumptions are in the [methodology](METHODOLOGY.md).
