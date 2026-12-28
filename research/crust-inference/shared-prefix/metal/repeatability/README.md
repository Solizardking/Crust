# Do the short-prefix p90 losses repeat?

CPP-METAL-03 (#973), source and prior receipts pinned to #970 merge 1ac6776b0af37c720d29ea59eaad63b8a1f65817. Both prior losses disappeared in these runs. On the same physical M1 Pro the tiled p90 was lower than both controls in all four comparisons. Absolute latency still varied materially between runs.

## P=1024, milliseconds (median / p90)

|Agents|Heads|Order|Independent|Shared|Tiled|Prior tiled / independent p90 ratio|New ratio|
|---:|---:|---|---:|---:|---:|---:|---:|
|4|4|forward|2.811 / 3.211|4.337 / 4.618|0.485 / 0.556|0.260|0.173|
|4|4|reverse|3.180 / 4.141|4.485 / 6.382|0.526 / 0.911|1.068|0.220|
|8|1|forward|2.826 / 3.162|3.443 / 3.713|0.442 / 0.506|0.210|0.160|
|8|1|reverse|5.448 / 9.069|6.416 / 9.659|0.844 / 1.420|1.367|0.157|

All five increases against the matching prior run were at 8 agents, one head, reverse. Independent median/p90 rose from 4.026/5.113 and shared from 5.360/7.125. Tiled median rose from 0.603. Every reverse median and p90 here exceeded its forward counterpart. The audit prints all 24 prior/current comparisons and all tiled/control ratios. A nine-sample nearest-rank p90 was the maximum. With 101 samples it is rank 91. Sample count, run order and machine conditions can all affect the result. These two runs cannot establish causality or guarantee tail behavior.

## Design

The runner adapts ../multihead/multi.swift. Same seed 878, generation order, width 64, private suffix 32, per-head slices and safe Metal math. P=1024,4096,16384 crossed with 1,2,4,8,16 agents plus the 17×3 tail. Each of the two timing cases gets one warmup and 101 interleaved rounds for each of three variants in each order (1,212 measured dispatches and 12 warmups). Rotate the starting variant each round and reverse the variant order in pass two. Commit through completion and status check, excluding setup and output checks. Every timed output and warmup must match stable double-precision CPU softmax rounded to float within 2e-5 + 1e-4 × abs(reference).

Forward also runs the full correctness suite after each shape's timing block. Reverse skips that suite and preserves the input stream. This workload difference limits comparisons between orders. For each shape and variant, compare H=1,4,8 against actual solo dispatches. All 239,616 scalar pairs matched bitwise across 624 head checks. Maximum CPU error 1.342e-7 or less. As a benign indexing control each slice must also differ from the next head's CPU reference (wrap at eight) outside tolerance in at least one component.

For each of the 624 targets, add 0.25 to that head's prefix and suffix values, dispatch, restore the original values, and compare with the grouped baseline. Maximum deviation from the expected shift was below 2.76e-6. All untouched outputs stayed bitwise identical. JSON records the checks. Replay Swift to check the actual floats.

## Offline replay

Apple M1 Pro, macOS 27.3 (26C62), Xcode 27.3 (27C47), Apple Swift 6.4.4 (swiftlang-6.4.4.3.6 clang-2100.5.3.3), arm64. Run here in a disposable checkout. The last two dispatch runs replace the local sample files.

~~~sh
shasum -a 256 -c SHA256SUMS
python3 audit.py
xcrun swiftc -O -framework Metal repeatability.swift -o repeatability
REVERSE=0 ./repeatability ../attention.metal ../tiled.metal > forward.json
REVERSE=1 ./repeatability ../attention.metal ../tiled.metal > reverse.json
python3 audit.py
~~~

Synthetic attention only. No full-model throughput inference. Apache-2.0. OpenAI Codex assisted with code, local execution, checks and documentation.
