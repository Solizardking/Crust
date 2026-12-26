# PL-04: Reproducible Solana CU, sBPF ELF Size, and Local C/x86-64 Measurements for Isolated Toy Arithmetic Kernels

- **Bounty slot:** PL-04 (`@honru09`, deadline `2027-01-06`)
- **Issue:** https://github.com/Solizardking/Crust/issues/471
- **Allocation comment:** https://github.com/Solizardking/Crust/issues/471#issuecomment-8067973784
- **Confirmation comment:** https://github.com/Solizardking/Crust/issues/471#issuecomment-8074887393
- **Evidence status:** Verified Solana CU and sBPF ELF size via pinned Crust compiler (Z3-proved compile, `z3-solver==5.5.0`, receipt [`pl04_kernels.proof.json`](./pl04_kernels.proof.json)) + local LiteSVM (`solders==0.29.0`) on synthetic accounts, alongside verified local C/x86-64 artifact size, static instruction count, and wall-clock runtime across `-O2` and `-Os` on the exact same 93 synthetic fixtures (see [Label](#label-what-this-does-and-does-not-show) and [Limitations](#limitations)).

---

## Question / Answer

**Question:** For six isolated, checked `uint64_t` toy arithmetic kernels (`checked_add`, `mul_div_floor`, `mul_div_ceil`, `clamp`, `fee_split_bps`, `sum_rows`) evaluated on identical synthetic boundary fixtures (93 vectors):
1. What are the verified Solana Compute Units (`compute_units_consumed`) in local LiteSVM and the compiled sBPF ELF size when compiled with the pinned Crust compiler?
2. What are the verified x86-64 C artifact sizes, static instruction counts, and local wall-clock runtimes across `-O2` and `-Os`?

**Answer — Solana CU & sBPF ELF (from [`cu-results.json`](./cu-results.json), 93/93 fixtures verified in LiteSVM, 2/2 identical reps):**

- **Compiled sBPF ELF (`pl04_kernels.so`, Crust commit `8a4c33706bdf`, Z3-proved, sBPF v3):** **7,632 bytes** total ELF file, **7,512 bytes** executable text segment (`phdr:executable`, offset `120`, 0 section headers, **925** decoded sBPF instructions, SHA-256 `bbafc2e84aa44ecd69f6cc88d932515b84b7314fb53f234f6032d77a5cd4a734`). Proof receipt [`pl04_kernels.proof.json`](./pl04_kernels.proof.json): `status: proved`, bytes proved against source meaning (189 paths, 4,482 queries), **0 rules written** (no `ensure`/`always`/`once` rules, so nothing beyond source semantics is checked), `z3: 5.5.0`, ~13 s. Default `--network both`, `--network devnet`, `--network mainnet`, and `--optimize` all produce the exact same `.so` byte-for-byte.
- **No-op baseline (`noop`, writes `out.value = 0`):** **32 CU** gross (deterministic across reps).
- **Per-kernel accepted CU (gross / net vs `noop` 32 CU / dispatch-adjusted net):**
  - `checked_add` (9 acc): **43 / 11 / 3 CU** (min=mean=max; refused 4 vecs: **42 CU** gross, err `2`).
  - `mul_div_floor` (16 acc): **95–133** gross (mean **101.50**), net **63–101**, dispatch-adj **47–85**; refused (4 vecs): **48–91** gross (err `6000` for `d==0`, `2` for overflow).
  - `mul_div_ceil` (15 acc, `muldiv`-only identity): **64–236** gross (mean **164.53**), net **32–204**, dispatch-adj **5–177**; refused (5 vecs): **59–241** gross (err `6001` for `d==0`, `2` for quotient or ceil-only overflow).
  - `clamp` (10 acc): **77–80** gross (mean **78.80**), net **45–48**, dispatch-adj **7–10**; refused (2 vecs): **71** gross (err `6002`).
  - `fee_split_bps` (16 acc): **129–143** gross (mean **130.75**), net **97–111**, dispatch-adj **54–68**; refused (3 vecs): **75** gross (err `6003`).
  - `sum_rows` (7 acc, **unrolled-constant form over `i=0..63`, NOT a loop**): **210–530** gross (mean **299.29**), net **178–498**, dispatch-adj **130–450** (exact formula `210 + 5*n` gross CU for `0 <= n <= 64`); refused (2 vecs): **80** gross (err `6004`).

**Answer — Local C/x86-64 Reference (GCC 13.3.0, from [`results.json`](./results.json), 93/93 fixtures verified on `-O2` and `-Os`):**

- **Isolated kernels `.text` (`kernels_only_*.o`, GCC 13.3.0):** **500 bytes** at `-O2` (sum of 6 symbol sizes = 473 B + 27 B inter-function alignment padding) vs **410 bytes** at `-Os` (sum of 6 symbol sizes = 410 B, **-18.0%** `.text` reduction).
- **Full harness object `.text` (`kernels_*.o`, GCC 13.3.0):** **2,500 bytes** (`-O2`) vs **1,967 bytes** (`-Os`, **-21.3%**).
- **Linked executable `.text` (`kernels_*`, GCC 13.3.0):** **7,150 bytes** (`-O2`) vs **5,406 bytes** (`-Os`, **-24.4%**); whole ELF binary file size is **21,496 bytes** (`-O2`) vs **21,560 bytes** (`-Os`, +64 B due to ELF section/segment layout despite smaller `.text`).
- **Per-kernel x86-64 size & instruction range (GCC 13.3.0):** Smallest is `checked_add` (**27 B / 10 insns** at `-O2`; **22 B / 9 insns** at `-Os`). Largest is `mul_div_ceil` (**121 B / 40 insns** at `-O2`; **131 B / 44 insns** at `-Os` — the one kernel that grows under `-Os` due to register spilling around 128-bit div/mod). On GCC 13.3.0, isolated (`kernels_only_*.o`) and linked executable symbol sizes are `identical` (`+0 B`) for all 6 kernels; across newer compilers such as Debian GCC 14.2.0 (`sum_rows`: 100 B isolated vs 116 B linked), `measure.py` reports both sizes separately and classifies differences as `compiler/optimization-context-dependent` (see [Isolated vs Linked Symbol Sizes](#isolated-vs-linked-symbol-sizes-compiler--optimization-context-dependence)).
- **Local x86-64 median wall-clock runtime (GCC 13.3.0, 5 repetitions, `CLOCK_MONOTONIC`, NOT Solana CU):** `-O2` is faster than `-Os` on every kernel, spanning **2.7415 ns/op** (`clamp`) to **14.2982 ns/op** (`sum_rows` across its 9 fixtures) at `-O2`, vs **3.5078 ns/op** (`checked_add`) to **16.3277 ns/op** (`sum_rows`) at `-Os`. Fixed-`n` `sum_rows` scales linearly with `n`: **2.5232 → 5.5879 → 8.7127 → 15.7906 ns/op** for `n ∈ {1, 4, 8, 16}` at `-O2`.
- **Solana CU & sBPF ELF evidence unchanged:** All Solana CU measurements (`cu-results.json`), Crust source (`pl04_kernels.crust`), Z3 proof receipt (`pl04_kernels.proof.json`), fixtures (`fixtures.json`), and C kernel implementations (`kernels.c`) are untouched from the originally reproduced run.

---

## Label: What This Does and Does Not Show

| Category | Status | Scope |
|---|---|---|
| Verified arithmetic correctness vs independent Python oracle | **Shown** | 93 synthetic vectors across 6 kernels verified in LiteSVM (Crust sBPF) AND on C `-O2` / `-Os` |
| **Solana Compute Units (CU)** on local LiteSVM | **Shown** | `compute_units_consumed` per vector + accepted/refused aggregates + `noop` baseline + dispatch-skip breakdown in `cu-results.json` (`solders==0.29.0`, synthetic accounts, offline) |
| **sBPF ELF `.so` binary & executable text size** | **Shown** | Whole `.so` (7,632 B), executable text (7,512 B), 925 decoded sBPF v3 instructions, SHA-256 (`pl04_kernels.so`) |
| Deterministic x86-64 artifact & `.text` sizes (GCC 13.3.0) | **Shown** | Full ELF binary, full `.o`, isolated `-DKERNELS_ONLY` `.o`, and per-kernel isolated vs linked ELF symbol sizes with delta & classification (`results.json`) |
| Deterministic x86-64 static instruction counts | **Shown** | `objdump -d --no-show-raw-insn` instructions inside each kernel's ELF symbol bounds |
| Local host x86-64 wall-clock runtime (`ns/op`, 5-rep median) | **Shown** | Synthetic fixture workloads on this Linux x86-64 CPU only (strictly separate from Solana CU) |
| **Formal Z3 proof receipt** | **Shown** | [`pl04_kernels.proof.json`](./pl04_kernels.proof.json): `status: proved` (`z3-solver==5.5.0`), compiled bytes proved against source meaning; **0 rules written**, so no `ensure`/`always`/`once` rule beyond source semantics is checked. Correctness additionally rests on 93-vector LiteSVM + oracle + exhaustive `sum_rows` + 271,118-case `mul_div_ceil` checks |
| **Loop-based `sum_rows` CU in Crust** | **NOT shown** | Crust general programs lack loops and XOR; `sum_rows` is an unrolled-constant form (`i=0..63`), disclosed explicitly |
| **Live-network / production transaction cost** | **NOT shown** | Synthetic inputs/accounts only; no real keys, signing for live clusters, CPI, or deployment |

---

## Pinned Sources & Environment

| Item | Pinned Value |
|---|---|
| Upstream Crust `main` commit | `8a4c33706bdf7570876e55c54f2006e7ede643d1` (compiled from an isolated copy; original clone untouched) |
| Crust compile command | `./crust program pl04_kernels.crust --network both --out-dir <tmp_build_dir>` (proved compile; `--no-proof` also supported by `cu_measure.py`) |
| Z3 solver | `z3-solver==5.5.0` (wheel `5.5.0.0`, matching `native/requirements-install.lock` pin; proof ~13 s) |
| Local Solana VM | `solders==0.29.0` (`solders.litesvm.LiteSVM`, wheel dep `jsonalias==0.1.1`; synthetic fixed-seed payer, offline) |
| C compiler | `gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0` |
| Disassembler / binutils | `GNU objdump (GNU Binutils for Ubuntu) 2.42` (`readelf`, `size` from same suite) |
| Python runtime | `Python 3.12.3` (standard library for `oracle.py`/`measure.py`/`gen_crust_kernels.py`; `solders==0.29.0` + `z3-solver==5.5.0` for `cu_measure.py`) |
| OS / architecture | `Linux 7.0.0-58-generic #1 SMP PREEMPT_DYNAMIC Thu Dec 17 13:49:52 UTC 2026 x86_64` |
| Host CPU | `AMD EPYC 9D25 126-Core Processor` (4 logical CPUs exposed to container) |
| C base compile flags | `-std=c11 -Wall -Wextra -Werror` plus `-O2` or `-Os` |

---

## Kernels

All six kernels operate on `uint64_t` inputs (using exact 128-bit intermediates where needed). In C (`kernels.c`), kernels use **refuse-with-flag** semantics (`ok = 1` + exact result, or `ok = 0` + all value fields `0`). In Crust (`pl04_kernels.crust`), accepted calls (`expected ok == 1`) succeed and write the exact result field(s) to the `Output` account, while refused calls (`expected ok == 0`) fail with a program error (`2` for checked arithmetic trap, `6000..6004` for `require`) and leave the `Output` account unchanged.

| Kernel | Signature | Semantics | Refuse Conditions | Crust Implementation Notes |
|---|---|---|---|---|
| `checked_add` | `(a, b) -> value` | `a + b` | `a > UINT64_MAX - b` (overflow) | `out.value = a + b;` (checked trap err `2`) |
| `mul_div_floor` | `(a, b, d) -> value` | `floor((a * b) / d)` | `d == 0` or quotient `> UINT64_MAX` | `require d > 0;` (err `6000`) + `muldiv(a, b, d)` (err `2`) |
| `mul_div_ceil` | `(a, b, d) -> value` | `ceil((a * b) / d)` | `d == 0` or ceil result `> UINT64_MAX` | Exact `muldiv`-only identity (see below; `ceildiv` unsupported in general Crust programs) |
| `clamp` | `(x, lo, hi) -> value` | `min(max(x, lo), hi)` | `lo > hi` | `require lo <= hi;` (err `6002`) + nested `if/else` |
| `fee_split_bps` | `(amount, bps) -> (fee, net)` | `fee = floor(amount * bps / 10000)`, `net = amount - fee` | `bps > 10000` | `require bps <= 10000;` (err `6003`) + `muldiv` + checked `sub` |
| `sum_rows` | `(n) -> value` | `sum_{i=0}^{n-1} (((i+1)*37) ^ ((i*i)+11))` | `n > 64` (`SUM_ROWS_CAP = 64`) | **Unrolled-constant form** (`require n <= 64`, err `6004`; 64 `if n > i` additions of oracle-precomputed `C_i`; **NOT a loop**) |

---

## Fixtures

[`fixtures.json`](./fixtures.json) contains **93 synthetic test vectors** generated directly by [`oracle.py`](./oracle.py) (`python3 oracle.py generate`) so expected values agree with the independent exact-integer Python reference by construction. The exact same `fixtures.json` file is executed by Crust/LiteSVM (`cu_measure.py`) and by both C `-O2` and `-Os` builds (`measure.py`).

| Kernel | Vector Count (Acc / Rej) | Boundary Coverage |
|---|---:|---|
| `checked_add` | 13 (9 / 4) | `0`, `1`, `UINT64_MAX`, `UINT64_MAX - 1 + 1`, overflow by 1, `2^63 + (2^63 - 1)`, `2^63 + 2^63`, `UINT64_MAX + UINT64_MAX` |
| `mul_div_floor` | 20 (16 / 4) | `0`, `1`, `UINT64_MAX`, `d == 0` (refuse), exact division, remainder `1`, remainder `d - 1`, 128-bit intermediates (`M*M/M`, `M*6/7`), `(M-1)*(M-1)/(M-2) == M`, quotient overflow |
| `mul_div_ceil` | 20 (15 / 5) | Identical 20 inputs to `mul_div_floor`, exercising ceil rounding on remainder `1` and `d - 1`, exact division, and ceil-only overflow at `(M-1)*(M-1)/(M-2)` (refused) |
| `clamp` | 12 (10 / 2) | All-zero, below `lo`, at `lo`, inside `(lo, hi)`, at `hi`, above `hi`, `0` and `UINT64_MAX` extremes, point range `lo == hi`, inverted bounds `lo > hi` (refused) |
| `fee_split_bps` | 19 (16 / 3) | `amount` in `{0, 1, 9999, 10000, 10001, 1000000, UINT64_MAX}`; `bps` in `{0, 1, 250, 9999, 10000}` plus refuse boundaries `10001` and `UINT64_MAX` |
| `sum_rows` | 9 (7 / 2) | `n ∈ {0, 1, 4, 8, 16, 32, 64 (cap)}` plus refuse boundaries `65 (cap + 1)` and `UINT64_MAX` |
| **Total** | **93 (73 / 20)** | All synthetic; zero keys, addresses, or live data |

---

## Solana CU & sBPF ELF Results (Crust + LiteSVM)

### Program Design & Disclosures

1. **Uniform ABI (`pl04_kernels.crust`, generated by [`gen_crust_kernels.py`](./gen_crust_kernels.py)):** One general Crust program (`program pl04_kernels;`) with one account type `account Output { value: u64, fee: u64, net: u64 }` (32 bytes = 8-byte Anchor discriminator + three `u64` fields) and 7 instructions in source order: `noop`, `checked_add`, `mul_div_floor`, `mul_div_ceil`, `clamp`, `fee_split_bps`, `sum_rows`.
2. **Z3-proved compilation:** Compiled with `./crust program pl04_kernels.crust --network both --out-dir <tmp>` (`z3-solver==5.5.0`); receipt [`pl04_kernels.proof.json`](./pl04_kernels.proof.json) reports `status: proved` in ~13 s (189 paths, 4,482 queries; 0 rules written, so only source semantics — not any additional `ensure`/`always`/`once` rule — is proved). Correctness is additionally established empirically via the mandatory LiteSVM oracle gate (93/93 fixture vectors verified against both `fixtures.json` and live `oracle.py`, plus 67/67 exhaustive `sum_rows` checks `n ∈ 0..64, 65, UINT64_MAX`, plus 271,118-case pre-verification of the `mul_div_ceil` identity).
3. **Single `.so` across networks & `--optimize`:** Because `pl04_kernels` has no wallet SOL sends (no System Program account), `--network both`, `--network devnet`, `--network mainnet`, and `--optimize` all emit the exact same 7,632-byte `.so` (`bbafc2e84aa44ecd69f6cc88d932515b84b7314fb53f234f6032d77a5cd4a734`).
4. **`mul_div_ceil` exact `muldiv` identity:** Crust's general program compiler (`compiler/program_sbpf.py`) rejects `ceildiv` with `CompileError`. We implement exact `ceil((a * b) / d)` via:
   - `require d > 0;` if `b == 0`, result is `0`; else `q = muldiv(a, b, d);` remainder is nonzero iff `muldiv(q, d, b) < a`, in which case `out.value = q + 1` (trapping with error `2` on `q == UINT64_MAX`), else `out.value = q`.
   - An earlier equivalent form dividing by `a % d` (`muldiv(s, d, a0) < b`) compiled `--no-proof` (7,744-byte ELF) but the Z3 prover could not discharge its division precondition (`division needs a non-negative dividend and a positive divisor`, NOT PROVED in 12.1 s); the form above proves and is 112 bytes smaller.
   - Pre-verified against `oracle.mul_div_ceil` on **271,118** exhaustive (`0..40` all triples), boundary-cross-product, and full-64-bit random triples with **0 mismatches**.
5. **`sum_rows` unrolled-constant disclosure:** Crust general programs have no loops and no bitwise XOR. [`gen_crust_kernels.py`](./gen_crust_kernels.py) precomputes `C_i = ((i + 1) * 37) ^ ((i * i) + 11)` for `i = 0..63`, asserts exact equality with `oracle.sum_rows(n)` for every `n ∈ 0..64`, and emits 64 conditional additions (`if n > i { out.value = out.value + C_i; }`). **This is an unrolled-constant form, NOT a loop.** Its CU reflects 64 conditional branch checks (`128 CU` fixed scan) plus `5 CU` per active row (`i < n`).
6. **Verification gate & sentinel check (`cu_measure.py`):** Before every vector call in LiteSVM (`sigverify=True`, fixed-seed synthetic payer `Keypair.from_seed(bytes(range(32)))`), the `Output` account is initialized to sentinel values `(0xDEADBEEF11111111, 0xDEADBEEF22222222, 0xDEADBEEF33333333)`. Accepted calls must succeed, write the exact expected field(s), and leave untouched fields equal to sentinel; refused calls must fail with error `2` or `>= 6000` and leave all 3 fields strictly unchanged. Every vector is executed **2 times** (`--reps 2`) and asserted to produce strictly identical CU on both reps. Any mismatch suppresses all ELF and CU metrics and exits nonzero.
7. **Baseline & dispatch-position accounting:**
   - **Gross CU:** raw LiteSVM `meta.compute_units_consumed()` for the transaction.
   - **Net CU vs `noop`:** `gross_cu - 32` (`noop` at instruction index 0 writes `out.value = 0;` and costs **32 CU** = 11 dispatch + 17 `mut Output` account checks + 2 write-zero + 2 return).
   - **Dispatch-adjusted net CU:** Crust emits a linear instruction dispatcher (`compiler/program_sbpf.py`); each prior instruction skipped adds **8 CU** (if instruction data length differs) or **11 CU** (if length matches and discriminator is compared). Verified directly from the ELF, the per-instruction skip offsets are: `noop=0`, `checked_add=8`, `mul_div_floor=16`, `mul_div_ceil=27`, `clamp=38`, `fee_split_bps=43`, `sum_rows=48`. Subtracting `dispatch_skip_cu` isolates the kernel delta independent of instruction ordering.

### sBPF ELF Artifact Identity (`pl04_kernels.so`)

| Metric | Value |
|---|---|
| Whole ELF file size | **7,632 bytes** |
| Executable sBPF text size | **7,512 bytes** (`phdr:executable`, file offset `120`; 1 `PT_LOAD`, 0 section headers) |
| Decoded sBPF instructions | **925** (`sBPF v3`, `EM_BPF`) |
| `pl04_kernels.so` SHA-256 | `bbafc2e84aa44ecd69f6cc88d932515b84b7314fb53f234f6032d77a5cd4a734` |
| `pl04_kernels.idl.json` SHA-256 | `160fd6ecacacee4b9b200105bf9916dad84cb2b58aedd935ad81c04bae220898` |
| `pl04_kernels.crust` SHA-256 | `a53c71072c7ed181b920237a30da485768417e1e810d1ca6236b932d1489cee0` |
| Proof receipt | [`pl04_kernels.proof.json`](./pl04_kernels.proof.json) (`status: proved`, `z3: 5.5.0`, 0 rules; `seconds` field varies per run) |
| Baseline `noop` gross CU | **32 CU** (reps: `[32, 32]`) |

### Per-Kernel LiteSVM CU — Accepted Vectors (73/73 PASS, 2 identical reps each)

| Kernel | Idx | Dispatch Skip CU | Acc Vecs | Gross CU (Min / Mean / Max) | Net CU vs `noop` (Min / Mean / Max) | Dispatch-Adj Net CU (Min / Mean / Max) |
|---|---:|---:|---:|---:|---:|---:|
| `checked_add` | 1 | 8 | 9 | 43 / 43.00 / 43 | 11 / 11.00 / 11 | 3 / 3.00 / 3 |
| `mul_div_floor` | 2 | 16 | 16 | 95 / 101.50 / 133 | 63 / 69.50 / 101 | 47 / 53.50 / 85 |
| `mul_div_ceil` | 3 | 27 | 15 | 64 / 164.53 / 236 | 32 / 132.53 / 204 | 5 / 105.53 / 177 |
| `clamp` | 4 | 38 | 10 | 77 / 78.80 / 80 | 45 / 46.80 / 48 | 7 / 8.80 / 10 |
| `fee_split_bps` | 5 | 43 | 16 | 129 / 130.75 / 143 | 97 / 98.75 / 111 | 54 / 55.75 / 68 |
| `sum_rows` *(unrolled const, not a loop)* | 6 | 48 | 7 | 210 / 299.29 / 530 | 178 / 267.29 / 498 | 130 / 219.29 / 450 |

### Per-Kernel LiteSVM CU — Refused Vectors (20/20 PASS, account unchanged, 2 identical reps each)

| Kernel | Rej Vecs | Error Codes | Gross CU (Min / Mean / Max) | Net CU vs `noop` (Min / Mean / Max) | Dispatch-Adj Net CU (Min / Mean / Max) |
|---|---:|---|---:|---:|---:|
| `checked_add` | 4 | `2` (arith overflow) | 42 / 42.00 / 42 | 10 / 10.00 / 10 | 2 / 2.00 / 2 |
| `mul_div_floor` | 4 | `6000` (`d==0`), `2` (overflow) | 48 / 69.50 / 91 | 16 / 37.50 / 59 | 0 / 21.50 / 43 |
| `mul_div_ceil` | 5 | `6001` (`d==0`), `2` (q/ceil overflow) | 59 / 114.20 / 241 | 27 / 82.20 / 209 | 0 / 55.20 / 182 |
| `clamp` | 2 | `6002` (`lo > hi`) | 71 / 71.00 / 71 | 39 / 39.00 / 39 | 1 / 1.00 / 1 |
| `fee_split_bps` | 3 | `6003` (`bps > 10000`) | 75 / 75.00 / 75 | 43 / 43.00 / 43 | 0 / 0.00 / 0 |
| `sum_rows` | 2 | `6004` (`n > 64`) | 80 / 80.00 / 80 | 48 / 48.00 / 48 | 0 / 0.00 / 0 |

### `sum_rows(n)` LiteSVM CU Scaling (Unrolled-Constant Form, NOT a Loop)

| `n` | Gross CU | Net CU vs `noop` (32 CU) | Dispatch-Adj Net CU | Marginal CU per Row |
|---:|---:|---:|---:|---:|
| `0` | 210 | 178 | 130 | — (64 inactive `if n > i` checks = 128 CU) |
| `1` | 215 | 183 | 135 | +5.0 |
| `4` | 230 | 198 | 150 | +5.0 |
| `8` | 250 | 218 | 170 | +5.0 |
| `16` | 290 | 258 | 210 | +5.0 |
| `32` | 370 | 338 | 290 | +5.0 |
| `64` | 530 | 498 | 450 | +5.0 |

All 93 individual per-vector CU records (gross, net vs `noop`, dispatch-adjusted net, reps, and error codes) are recorded in [`cu-results.json`](./cu-results.json).

---

## Local C / x86-64 Method & Results (GCC 13.3.0)

### Method (`measure.py`)

1. **Identical inputs across builds:** Both `-O2` and `-Os` compile the same [`kernels.c`](./kernels.c) and load the same [`fixtures.json`](./fixtures.json) at runtime. The C harness parses only `"kernel"` and `"inputs"` (never `"expected"`), checks internal algebraic invariants on every call, and prints one canonical line per vector (`kernel inputs... -> outputs...`).
2. **Mandatory verification gate:** [`measure.py`](./measure.py) compiles each build and runs `oracle.py` verification line-by-line against BOTH `fixtures.json` expected values AND live Python exact-integer recomputation BEFORE collecting any size, instruction count, or timing metric. If verification fails, `measure.py` records `verified: false`, omits all size/instruction/benchmark sections for that build, and exits nonzero.
3. **Artifact & symbol size measurement:** For each verified build, `measure.py` builds three targets in a fixed relative directory `_build/` (removed after run unless `--keep-build` is passed) so `STT_FILE` is always `"kernels.c"`:
   - Linked executable (`kernels_<opt>`): file size, `.text` section (`readelf -SW`), Berkeley `size`.
   - Full object (`-c`, `kernels_<opt>.o`): file size, `.text` section, Berkeley `size`.
   - Isolated kernels-only object (`-DKERNELS_ONLY -c`, `kernels_only_<opt>.o`): excludes `main`, JSON loader, and timing harness so `.text` reflects ONLY the 6 kernel functions. For every kernel, `measure.py` records both ELF symbol sizes (`readelf -sW`) separately — `symbol_text_bytes_isolated` (from `kernels_only_<opt>.o`, also kept in `symbol_text_bytes` for backward compatibility) and `symbol_text_bytes_linked` (from the linked executable) — together with `symbol_size_delta_bytes` (`linked - isolated`) and `symbol_size_classification` (`"identical"` when equal, `"compiler/optimization-context-dependent"` when they differ).
4. **Static instruction count:** `objdump -d --no-show-raw-insn` on `kernels_only_<opt>.o`, counting every decoded instruction whose address falls inside each kernel's isolated ELF symbol bounds `[st_value, st_value + st_size)` (excluding inter-function alignment padding outside `st_size`, and separately reporting internal alignment `nop`s inside `st_size`).
5. **Local runtime benchmarking:** `./kernels_<opt> bench 500000 fixtures.json` runs **500,000 outer iterations** over each kernel's fixture subset (4.5M–10.0M calls per kernel per repetition) plus fixed-`n` scaling loops for `sum_rows` at `n ∈ {1, 4, 8, 16}` (4.0M calls each), accumulating a 64-bit checksum so no call can be dead-code eliminated. `measure.py` executes **5 independent repetitions**, asserts identical checksums across all repetitions AND across both `-O2` and `-Os`, and reports median, min, and max `ns/op`.
6. **Negative control verification (performed in scratch copies):** Confirmed that perturbing an expected value in `fixtures.json` (`checked_add_01` `0 -> 999`) or breaking kernel math (`sum_rows` in `kernels.c`, `checked_add` in `pl04_kernels.crust`) causes BOTH `measure.py` and `cu_measure.py` to exit nonzero (`rc=1`) and suppress all size/instruction/runtime/CU outputs.

### Isolated vs Linked Symbol Sizes (Compiler / Optimization-Context Dependence)

In the initial PR revision, `measure.py` asserted strict equality between each kernel's ELF symbol `st_size` in `kernels_only_<opt>.o` and in the linked executable `kernels_<opt>`. During maintainer reproduction on **Debian GCC 14.2.0**, `sum_rows` compiled to **100 bytes** in `kernels_only_O2.o` versus **116 bytes** in the linked executable (`+16 B`), tripping that assertion even though all 93/93 fixtures verified identically.

This difference is **compiler/optimization-context-dependent**, not a correctness bug:

- `kernels_only_<opt>.o` compiles `kernels.c` with `-DKERNELS_ONLY` (only the 6 kernel definitions in the translation unit).
- The linked executable compiles the full `kernels.c` translation unit (kernels alongside `main`, fixture parsing, and benchmark loops). Even with `__attribute__((noinline))` and external linkage, compiler passes such as IPA analysis, branch/loop alignment, or instruction scheduling heuristics across compiler releases (e.g., GCC 13.3.0 vs Debian GCC 14.2.0) can emit slightly different internal code layout or padding inside a kernel function when callers exist in the same translation unit.
- `measure.py` therefore reports `symbol_text_bytes_isolated` (retained as `symbol_text_bytes` for backward compatibility), `symbol_text_bytes_linked`, `symbol_size_delta_bytes`, and `symbol_size_classification` (`"identical"` vs `"compiler/optimization-context-dependent"`) for every kernel, while keeping the mandatory 93/93 oracle verification gate unchanged.
- An offline regression self-test (`python3 measure.py --selftest-symbol-sizes`) verifies synthetic differing sizes (`100` vs `116`, plus negative delta `116` vs `100`) do not raise, report both sizes with `"compiler/optimization-context-dependent"`, and classify equal sizes (`100` vs `100`) as `"identical"`.
- **Unchanged Solana evidence:** All Solana CU measurements (`cu-results.json`), Crust source (`pl04_kernels.crust`), Z3 proof receipt (`pl04_kernels.proof.json`), fixtures (`fixtures.json`), and C kernel semantics (`kernels.c`) remain byte-for-byte unchanged.

### Whole-Artifact x86-64 Sizes (GCC 13.3.0, Deterministic)

| Build | Oracle Verify | Binary File (B) | Binary `.text` (B) | Binary `size` text/data/bss (B) | Full `.o` File (B) | Full `.o` `.text` (B) | Kernels-Only `.o` File (B) | Kernels-Only `.text` (B) | Kernels-Only `size` dec (B) |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| `-O2` | PASS (93/93) | 21,496 | 7,150 | 12,772 / 800 / 16 | 17,800 | 2,500 | 2,400 | 500 | 724 |
| `-Os` | PASS (93/93) | 21,560 | 5,406 | 11,020 / 800 / 16 | 14,968 | 1,967 | 2,304 | 410 | 634 |
| Delta (`-Os` vs `-O2`) | — | +64 (+0.3%) | -1,744 (-24.4%) | — | -2,832 (-15.9%) | -533 (-21.3%) | -96 (-4.0%) | -90 (-18.0%) | -90 (-12.4%) |

*Note (GCC 13.3.0):* Berkeley `size` (`text` column) sums `.text` plus read-only alloc sections such as `.eh_frame` and `.note.gnu.property`, whereas `readelf -SW` gives exact `.text` code bytes. For `kernels_only_O2.o`, `.text` (500 B) = sum of 6 kernel symbol sizes (473 B) + 27 B of 16-byte inter-function alignment padding; for `kernels_only_Os.o`, `.text` (410 B) = sum of 6 kernel symbol sizes (410 B) with 0 B padding.

### Per-Kernel x86-64 Symbol Size, Static Instruction Count, and Local Runtime (GCC 13.3.0)

*All 6 kernels have identical isolated and linked symbol sizes (`delta = +0 B`, classification `"identical"`) on Ubuntu GCC 13.3.0 (`results.json`).*

| Kernel | `-O2` Iso / Lnk B | `-O2` Insns (Non-NOP) | `-O2` Median ns/op (Min–Max) | `-Os` Iso / Lnk B | `-Os` Insns (Non-NOP) | `-Os` Median ns/op (Min–Max) | Checksum (Both Builds) |
|---|---:|---:|---:|---:|---:|---:|---|
| `checked_add` | 27 / 27 | 10 (10) | 3.0661 (2.9700–3.7422) | 22 / 22 | 9 (9) | 3.5078 (3.4254–6.3663) | `0x83c5d6167d664100` |
| `mul_div_floor` | 89 / 89 | 30 (29) | 5.2453 (5.1558–5.7737) | 77 / 77 | 28 (28) | 6.3702 (5.8661–13.0162) | `0x0f21f1c02985ef80` |
| `mul_div_ceil` | 121 / 121 | 40 (39) | 6.2807 (6.1823–6.4797) | 131 / 131 | 44 (44) | 7.4794 (7.2152–9.9982) | `0x00b58249041f5c00` |
| `clamp` | 48 / 48 | 16 (15) | 2.7415 (2.6752–2.8743) | 39 / 39 | 15 (15) | 4.2934 (4.2679–4.5411) | `0x6177d5ca84760d80` |
| `fee_split_bps` | 88 / 88 | 30 (29) | 4.5927 (4.5549–4.8558) | 77 / 77 | 29 (29) | 6.1362 (6.1158–6.3075) | `0x7d1bcf4d0fec2100` |
| `sum_rows` | 100 / 100 | 31 (28) | 14.2982 (14.2327–14.4707) | 64 / 64 | 23 (23) | 16.3277 (16.1128–17.3906) | `0xe540c462eea8a680` |
| **Sum of 6 symbols** | **473 / 473** | **157 (150)** | — | **410 / 410** | **148 (148)** | — | — |

### x86-64 `sum_rows(n)` Fixed-`n` Scaling (GCC 13.3.0, 4,000,000 ops/rep, 5 reps)

| `n` | `-O2` Median ns/op (Min–Max) | `-Os` Median ns/op (Min–Max) | Checksum (Both Builds) |
|---|---:|---:|---|
| `n = 1` | 2.5232 (2.5010–2.5744) | 3.5360 (3.5253–3.6198) | `0x764ca5fc6b310c00` |
| `n = 4` | 5.5879 (5.4784–6.2988) | 6.8385 (6.2068–7.0790) | `0x66fdc294ba647600` |
| `n = 8` | 8.7127 (8.7031–10.7325) | 11.7001 (10.7861–12.2715) | `0x4789b80f70130600` |
| `n = 16` | 15.7906 (15.7517–16.5455) | 20.6743 (18.9644–22.2475) | `0x4c7e5bad4c060600` |

---

## Reproduce

From this directory (`evidence/pl04-toy-kernel-cu-size/`):

```bash
# 1. Verify checksums of all files
sha256sum -c SHA256SUMS

# 2. (Optional) Verify deterministic generators match committed files
python3 oracle.py generate /tmp/fixtures_check.json && diff -u fixtures.json /tmp/fixtures_check.json
python3 gen_crust_kernels.py --check

# 3. Re-run Crust sBPF + LiteSVM CU measurement (requires Crust checkout at pinned commit + solders==0.29.0 + z3-solver==5.5.0 for proved compile; add --no-proof to skip proving)
#    If PYTHONNOUSERSITE=1 is set and solders was installed with --user, unset PYTHONNOUSERSITE or let cu_measure.py's fallback load user site-packages.
python3 cu_measure.py --crust-dir /path/to/Crust --reps 2

# 4. Run offline regression self-test for isolated vs linked symbol size reporting
python3 measure.py --selftest-symbol-sizes

# 5. Re-run C/x86-64 build, oracle verification gate, size/instruction/runtime measurement
python3 measure.py
```

**Input vs generated files in [`SHA256SUMS`](./SHA256SUMS):**
- **Source / deterministic files:** `kernels.c`, `oracle.py`, `measure.py`, `fixtures.json` (deterministic output of `oracle.py generate`), `gen_crust_kernels.py`, `pl04_kernels.crust` (deterministic output of `gen_crust_kernels.py`), `cu_measure.py`, `cu-results.json` (deterministic byte-for-byte output of `cu_measure.py` at pinned Crust commit + `solders==0.29.0` + `z3-solver==5.5.0`, except the `compile_stdout` proof-seconds text), `pl04_kernels.proof.json` (proof receipt; `seconds` varies per run), `REPORT.md`.
- **Wall-clock generated output:** `results.json` (overwritten by `python3 measure.py`). Re-running `python3 measure.py` on the same toolchain/architecture (`GCC 13.3.0`, x86-64) reproduces all deterministic fields in `results.json` (verification status, artifact sizes, per-kernel isolated/linked symbol bytes, static instruction counts, and benchmark checksums) identically, while wall-clock `ns/op` timing fields vary slightly across runs and will change the SHA-256 of `results.json`. Across different GCC versions (e.g., Debian GCC 14.2.0), isolated vs linked symbol sizes may differ and are reported separately with `"compiler/optimization-context-dependent"` classification rather than failing the harness.

---

## Limitations

1. **Proof scope (0 rules written):** The Z3 receipt ([`pl04_kernels.proof.json`](./pl04_kernels.proof.json), `status: proved`) proves the compiled bytes implement the source meaning, but the source declares no `ensure`/`always`/`once` rules, so no property beyond source semantics is checked (per the receipt's own limits: trusts the checker's sBPF model, Z3 refutations, Solana input layout and rollback-on-error; does not cover compute limits or the loader; an automated check, not an audit). Correctness of the kernel semantics themselves rests on empirical verification of all 93 fixtures against `fixtures.json` and live `oracle.py` in LiteSVM, 67/67 exhaustive `sum_rows` checks, and 271,118-case pre-verification of the `mul_div_ceil` identity.
2. **`sum_rows` in Crust is an unrolled-constant form, NOT a loop:** Crust's general program language does not support loops or bitwise XOR. `sum_rows` was expressed as 64 conditional additions (`if n > i`) of constants precomputed from `oracle.py`. Its CU (210–530 gross) reflects a linear scan of 64 conditionals (`128 CU` fixed + `5 CU` per active row) and is not directly comparable to a runtime loop that computes XOR terms dynamically.
3. **`mul_div_ceil` uses a 2-call `muldiv` identity:** Because general Crust programs do not support `ceildiv` natively, `mul_div_ceil` computes `q = muldiv(a, b, d)` plus one additional `muldiv(q, d, b) < a` remainder check (skipped when `b == 0`, hence the 64 CU minimum), which roughly doubles CU on large inputs (up to `236` gross CU vs `95–133` for `mul_div_floor`). A native `ceildiv` lowering (such as Crust's `sbpf-wide-expr` target) would be substantially cheaper.
4. **Linear dispatch-position overhead:** In a single multi-instruction Crust program, instructions are dispatched sequentially by account layout, instruction length, and 8-byte discriminator. Instructions later in `pl04_kernels.crust` pay `8–48 CU` of fixed skip overhead (`checked_add=8`, `mul_div_floor=16`, `mul_div_ceil=27`, `clamp=38`, `fee_split_bps=43`, `sum_rows=48`). Both gross/net CU and dispatch-adjusted net CU are reported so readers can separate program dispatch cost from kernel cost.
5. **x86-64 ELF and `ns/op` are not sBPF ELF or Solana CU:** Instruction encoding, register file, calling convention, and 128-bit division lowering differ fundamentally between x86-64 (`gcc 13.3.0`) and Solana sBPF v3 (`Crust`). On x86-64, GCC lowers 128-bit division/modulo to external libgcc helpers (`__udivti3`, `__udivmodti4`) excluded from `kernels_only_*.o` symbol sizes, whereas Crust links a single shared sBPF 128-bit `divide` routine inside `pl04_kernels.so`. Furthermore, x86-64 per-kernel symbol sizes can differ between isolated objects and linked executables across compiler releases/optimization contexts (e.g., GCC 13.3.0 vs Debian GCC 14.2.0 `sum_rows` 100 B vs 116 B) and are therefore reported separately rather than asserted equal.
6. **Toy kernels, not production Solana programs:** These kernels omit PDA derivation, CPI dispatch, SPL token transfers, signer/authority hierarchies, and live-cluster fee/priority dynamics. Local LiteSVM CU reflects deterministic sBPF VM instruction execution on synthetic accounts only.
7. **Host timing variability (x86-64 only):** x86-64 `ns/op` numbers reflect only this Linux x86-64 host (`AMD EPYC 9D25`, shared container) and vary across runs; LiteSVM CU is strictly deterministic.

---

## AI Disclosure

This deliverable (C/Crust kernels, generator, fixtures, measurement harnesses, and report) was prepared with AI assistance (**Google Antigravity / Gemini** for implementation and CU measurement, **Muse** for task direction and independent verification). All measurements were produced by executing the included scripts locally: the C/x86-64 suite (`measure.py`) and the Crust/LiteSVM CU suite (`cu_measure.py`) were both verified on all 93 fixtures, checked for determinism (`cu-results.json` byte-identical across runs except proof-seconds text in `compile_stdout`; x86-64 deterministic fields identical across runs), and verified against negative controls confirming that perturbed fixtures or broken kernel math cause nonzero exits with all metrics suppressed.
