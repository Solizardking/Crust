# Independent synthetic attention heads on M1 Pro

CPP-METAL-02 · #966 · based on #962 at `f530bce32a039ce283e970acc2f1a4eadbc338c1`.

The tiled path batches work across heads. The split below makes both the amortization and any extra wait for the whole dispatch visible. Each replay has 480 timing rows, 4,320 measured samples, 480 warmups and 144 isolation probes.

### Longest case (P=16384, N=16), tiled, ms

|Order|Heads|Median|p90|Median/H|p90/H|
|---|---:|---:|---:|---:|---:|
|forward|1|4.4195|12.9828|4.4195|12.9828|
|forward|4|4.5387|7.6723|1.1347|1.9181|
|forward|8|4.6236|5.5338|0.5780|0.6917|
|reverse|1|4.2214|13.8209|4.2214|13.8209|
|reverse|4|4.1679|6.5005|1.0420|1.6251|
|reverse|8|4.2845|11.1297|0.5356|1.3912|

### Tiled regression counts over 15 shapes

Cells are slower-shape counts for median / p90. The final column is the median across shapes of combined median divided by summed solo medians. All per-shape comparisons including the extra P=17 probe are in the report output.

|Order|Heads|vs independent|vs shared|vs head 0|vs sum of solos|Median ratio|
|---|---:|---:|---:|---:|---:|---:|
|forward|1|0 / 0|0 / 0|—|—|—|
|forward|4|0 / 0|0 / 0|8 / 7|0 / 0|0.2493|
|forward|8|0 / 0|0 / 0|8 / 7|0 / 0|0.1272|
|reverse|1|0 / 1|0 / 0|—|—|—|
|reverse|4|0 / 1|0 / 0|7 / 7|0 / 0|0.2468|
|reverse|8|0 / 0|0 / 0|8 / 5|0 / 0|0.1223|

Across both orders the maximum absolute CPU discrepancy was 1.342e-7 or less (under 0.59% of tolerance). Peak errors for each head agreed between isolated and combined runs. Maximum shift error was below 2.76e-6. Eight heads took about 12–13% of the summed solo medians across shapes, yet total median latency exceeded head 0 in 8/15 shapes in each order.

Tiled p90 lost to independent on reverse (P,N,H)=(1024,8,1) by 36.7% and (1024,4,4) by 6.8%. On the extra (17,3) probe, p90 lost to independent at H=1 and 4 forward and H=1 reverse, also to shared at H=1 reverse. Run report.py to locate every regression, including increases against head 0.

## Reproduce

Run here on Apple silicon with Metal and Xcode. The recorded host was the same 16-GPU-core Apple M1 Pro as CPP-METAL-01, macOS 27.3 (26C62), Metal 4, Xcode 27.3 (27C47), Apple Swift 6.4.4 (swiftlang-6.4.4.3.6 clang-2100.5.3.3), arm64. Python 3 uses only the standard library.

~~~sh
shasum -a 256 -c SHA256SUMS
python3 report.py
xcrun swiftc -O -framework Metal multi.swift -o /tmp/crust-multi
REVERSE=0 /tmp/crust-multi ../attention.metal ../tiled.metal > /tmp/fwd.json
REVERSE=1 /tmp/crust-multi ../attention.metal ../tiled.metal > /tmp/rev.json
python3 report.py /tmp/fwd.json /tmp/rev.json
~~~

The report checks complete row sets, finite timings, order statistics, per-head divisions, recorded error bounds and isolation coverage. It prints every timing, then flags slower rows by metric including the tail probe. Replaying Swift checks numerical outputs. Expect timing variation.

## Design and audit trail

- Frozen input sources stay in the parent directory. At compile time the runner adds a group coordinate and offsets for each head, converting the independent control's global lane to a local lane. Each head gets one threadgroup in one dispatch, with N threads for the independent and shared controls or 32N for tiled. Scalar strides use 64 floats, tiled strides use 32 float pairs. No change to the attention arithmetic. Safe math mode.
- Prefix P in {1024,4096,16384}, agents N in {1,2,4,8,16}, plus P=17 and N=3 to exercise a partial tile. Width 64 and private suffix length 32. Seed 878 advances continuously across shapes and all eight heads. Each head has distinct Q, prefix K/V and per-agent suffix K/V. H=1/4/8 uses the same first H slices. The runner also measures each of the eight slices alone (first=0 through 7, heads=1).
- One warmup then nine samples per case and variant. Rotate variant order each round, reverse the variant and case orders in the second run. Wall time in ms from command commit through synchronous completion and status check. Encoding, buffer setup, NaN fill, output readback and correctness work are outside. Median is sorted item 5 and nearest-rank p90 is item 9 (maximum). Small sample tails are noisy.
- Each output including warmup is checked against independently normalized stable Float64 CPU softmax rounded to Float32. Absolute error must be at most 2e-5 + 1e-4 × abs(reference). Error arrays follow head order starting at first. The isolation probe adds 0.25 to all prefix and suffix V components of head floor(H/2). Its outputs must shift by 0.25 within 2e-5 and every other head must stay bitwise identical. The inputs are restored between probes.
- Aggregate/H is amortized time. The solo rows measure actual single-head latency. vs_sum_solo compares a combined dispatch to the sum of the first H solo statistics, a descriptive proxy for serial work. A sum of p90s is not a measured serial p90. vs_head0 compares combined latency with just one head. Control ratios use the same H. A ratio above 1 flags any increase, with no significance filter.

Negative control (temporary copy): replace `q += queryBase;` with `q += 0;` and set `let shapes = [(17, 3)]`. With REVERSE=0 the solo slices still passed, then head 1 failed the four-head independent warmup with an oracle mismatch (exit 1). This simulates an incorrect query stride while keeping output addresses disjoint.

Synthetic local attention only. The measurements exclude model execution, end-to-end token throughput, sustained thermal behavior and other devices. No deployment or external services. Apache-2.0, adapted from the adjacent replay with AI assistance (OpenAI Codex) for code, checks and documentation.
