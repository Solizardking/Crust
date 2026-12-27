# Native Metal M2 candidate: independent tester wanted

This is an uncompiled experimental Swift + Metal reference, not a Crust-native GPU backend or model runtime. It compares two kernels with the same inputs and online softmax: independent per-sequence traversal and one threadgroup sharing staged prefix K/V rows, with private suffixes. No claimed speedup or actual memory traffic yet. A single row at a time is a correctness-oriented starting point, not the final optimized tiled kernel. Metal source uses MSL; no claim of zero C++-family syntax.

On Apple Silicon with the Xcode command-line tools, from this directory:
```sh
sh run.sh > metal-receipt.json
```
The harness uses deterministic synthetic inputs, 15 workloads (1/2/4/8/16 sequences, 1k/4k/16k prefix), per-output double-precision CPU oracle, 9 repeated dispatches, and reports elapsed time through GPU completion. It exits on any non-finite output or tolerance disagreement. This is a one-step single-head test, not 16-agent token throughput. Capture Apple model, OS, Xcode version, exact commit, compiler diagnostics, executable byte count, and the receipt. Submit a PR to research/crust-inference/shared-prefix/metal/receipts with reproducible results, including slower cases. No bounty payment implied. Do not fabricate GPU measurements if hardware is unavailable.

Future work: vectorized/tiled GPU kernel, full multi-head and model checkpoint integration, 32/128 decode steps with private continuation state, model/tokenizer pinning, real tokens/s and warm-start definition. Qualify every claim.
