# CPP-METAL-01 · M1 Pro replay

At 16,384 prefix rows and 16 queries, a 16-row tile took **4.21 and 4.41 ms**
versus **46.63 and 47.41 ms** for independent traversal. These are local,
synthetic, single-head wall times for one step. They measure neither end-to-end
decode nor memory traffic. The existing kernels and original replay are unchanged.

| Order | Independent | Shared | SIMD tile 16 | SIMD tile 1 (separate process) |
|---|---:|---:|---:|---:|
| Forward | 46.63 | 48.72 | 4.21 | 13.37 |
| Reverse | 47.41 | 48.78 | 4.41 | 13.48 |

Medians in ms. All 15 original shapes had lower median and nearest-rank p90
than both controls in both orders. Median independent/tiled ranged from
3.44 to 11.86 across those 30 comparisons. At the largest shape, changing
only the SIMD kernel's tile height from 1 to 16 gave 3.18× and 3.06× by median.
This distinguishes tiling from the combined effect of tiling, vector loads,
SIMD reduction and using 32 threads per query instead of one. The extra runs
were later, so clocks and load may differ.

**Regressions.** Against SIMD tile 1, tile 16 lost on p90 for (4096,1) and
(4096,2) in the forward run. For the 27 edge cases it lost on median to tile 1
19 times forward and zero times reversed. At (0,16) forward, shared took
0.379 ms vs 0.406 ms tiled. On edge p90, tile 16 lost to independent 3/27
and 5/27 times and to shared 5/27 and 2/27 times respectively. Short dispatches
are noisy. Nine samples make nearest-rank p90 the maximum. No outliers removed.

## Reproduce

From `research/crust-inference/shared-prefix/metal` on the research branch,
check the submitted files and print the complete per-shape median/p90 tables
with Python 3. The raw JSON includes warm-ups, every measured sample in order,
maximum absolute error and maximum fraction of the per-element tolerance.
The two prior receipts are the #906 replay, excluded from these comparisons.

~~~sh
shasum -a 256 -c SHA256SUMS
python3 report.py receipts/cpp-metal-01
~~~

Run fresh on Apple Silicon with Xcode. Use a new directory to retain the
published receipts. Only the tile height changes for the second pair of runs.

~~~sh
set -eu
out=$(mktemp -d)
xcrun swiftc -O -framework Metal compare.swift -o "$out/compare"
for order in 0 1
do
  REVERSE=$order "$out/compare" attention.metal tiled.metal > "$out/run-$order.json"
done
sed 's/constant uint tileRows = 16;/constant uint tileRows = 1;/' tiled.metal > "$out/single.metal"
for order in 0 1
do
  REVERSE=$order "$out/compare" attention.metal "$out/single.metal" > "$out/single-$order.json"
done
python3 report.py "$out"
~~~

For a negative check, deliberately skip partial tiles in a temporary copy.
The following failed at prefix 1, one query, tiled warm-up (exit 1).

~~~sh
sed 's/row < rows;/row < (rows == tileRows ? rows : 0);/' tiled.metal > "$out/omit-tail.metal"
"$out/compare" attention.metal "$out/omit-tail.metal"
~~~

## Method and limits

- Base 5be186be5c7c5260d01847ba7a1d221c6725d34e (#880). Physical Apple M1 Pro,
  16 GPU cores, 32 GiB, arm64 macOS 27.3 (26C62), Xcode 27.3 (27C47), Apple
  Swift 6.4.4 (swiftlang-6.4.4.3.6 clang-2100.5.3.3). Optimized binary 87,480 bytes,
  local SHA-256 da2c46d525d03e1149a1c2becf32a2c6a9af78838ea5825ba23aaa306ede457c.
  Build paths and signing can affect binary hashes. One runtime Metal library
  per process, safe math for all three variants. No compiler diagnostics.
- One threadgroup. Each SIMD32 group handles one query, each lane two columns.
  K and V take 2 × 16 × 64 × 4 = 8192 bytes of threadgroup storage. Each tile
  uses a load barrier and a reuse barrier. Reads and accumulation both stop at
  the remaining row count. Each query then consumes its own 32 suffix rows.
  Requires SIMD width 32 and capacity for 512 threads. One group limits GPU utilization.
- Original seed 878, FP32 inputs in the original draw order, width 64. After
  the original 15 shapes, test prefixes 0/1/15/16/17/31/32/33/1025 with 1/3/16
  queries. Empty prefix uses dummy buffers. Outputs are poisoned with NaNs
  before every dispatch. Double CPU softmax normalized over the full sequence,
  rounded to Float, checks every output including warm-up. Max absolute error
  1.044e-7 or less across all four runs, under 0.41% of the allowed
  2e-5 + 1e-4 × abs(reference) at every element.
- One warm-up per variant per shape, then nine rounds rotating the first
  variant each round. Reverse mirrors the variant order. Time begins immediately
  before commit and ends after completion and status check. Excludes allocation,
  encoding, output readback and CPU verification. No frequency or thermal controls.

Apache-2.0 under the repository license. compare.swift adapts run.swift from
the base above. Codex assisted implementation, local testing and analysis.
No external code, model weights, private data or deployment.
