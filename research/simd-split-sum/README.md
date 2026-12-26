# Crust research: proof-bounded split-u32 SIMD sum

Experimental, opt-in host lowering for a single exact typed scalar reduction. The current core compiler handles the scalar `.crust` source and generated Python; `lower.py` uses its real AST and type checker, recognizes only the guarded `add_u32(acc,x)` reduction, refuses modified semantics, and emits an AVX2 C-intrinsic **template**. It does not add a production array language or prove the emitted ELF. The host manages array memory, loop trips, and tails; only real u32 input arrays and n <= 2^32+1 are within the stated exact u64 sum contract. The supplied benchmark uses at most 4,194,304 elements. No Solana CU claims.

For each x, low = x mod 65536, high = floor(x/65536), so x = low + 65536*high. Each of eight AVX2 32-bit lanes accumulates at most 65,536 digits, each <= 65,535: 4,294,901,760 < 2^32. Fold each lane to u64 at tile boundaries and reconstruct; the maximum u64 global sum is safe for n <= 2^32+1. Z3 5.5.0 checks four scoped lemmas with unsatisfiable counterexamples and detects the 65,538-digit overflow case (SAT). The bound allows 65,537, but the implementation chooses 65,536 for a simple tile. No machine-code equivalence proof.

## Reproduction from this directory

Use the current repository root as PYTHONPATH; Python 3.12, Z3 5.5.0, GCC 14.2, x86-64 AVX2. No downloads in these commands. `bench.c` is an original reference template and harness.

    root=$(cd ../.. && pwd)
    "$root/crust" check split.crust
    "$root/crust" compile split.crust --target python --out scalar.py
    PYTHONPATH="$root" python3 lower.py generated.c
    python3 prove.py
    gcc -O3 -mavx2 -march=x86-64 -Wall -Wextra -Werror generated.c -o generated
    ./generated > raw-replay.csv

With the exact scalar functions, 10,006 boundary/seeded inputs matched Crust's interpreter and compiled Python. The generated host kernel and both C baselines passed 70 complete array cases (zero, max, alternating, low-half max, seeded random, odd tails and tile boundaries). Two semantic AST mutations were refused. The unspecialized C baseline is GCC's auto-vectorized u64 sum; the hand-tuned control uses AVX2 widening to four u64 lanes per add. The split path uses eight u32 lanes per add but two separate adds plus mask/shift. This is not a 2x speedup claim.

## Local timing receipt

AMD EPYC 9V74, GCC 14.2.0, CPU clock time in microseconds per approximately 4.19M total input elements, 21 shuffled trials per size. See raw.csv and receipt.json. Each round's checksum matches all three methods. This is a small local run, with real timing variance; earlier trial results varied and one small size loses in the latest run.

| Input length | Split us | Hand AVX2 widening us | GCC auto us |
|---:|---:|---:|---:|
| 1,024 | 251.513 | 249.049 | 242.239 |
| 65,536 | 216.862 | 253.986 | 252.354 |
| 1,048,576 | 236.951 | 242.079 | 248.458 |
| 4,194,304 | 435.475 | 472.941 | 499.340 |

The largest observed speedup over the widening control is 1.17x; the small case loses. Results are not a broad compiler or language ranking. Next: add a typed reduction operation to the host IR, prove its transform and checked guards including arbitrary inputs and tails, compile through the LLVM backend instead of a C template, add AVX-512 and NEON controls, use multiple independent machines and tuned multi-accumulator widening controls, and report losses. Preserve all arithmetic and overflow semantics. No production deployment.
