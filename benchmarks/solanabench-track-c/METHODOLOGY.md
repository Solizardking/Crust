# Method and limits

## What was held fixed

We used [Mycelium SolanaBench v0.1.0](https://github.com/useMycelium/mycelium-benchmarks/releases/tag/v0.1.0), Anza 10K. We downloaded and checked the 144 published Rootbit, Rattlec and Anza Rust ELFs against the pinned build manifest. A separate baseline replay reproduced the uncompressed 480,672-row CSV byte for byte. Its SHA-256 is `e6eb61a98c331be5e9d11793421cb6916db4299a898993a1e8727f46cf7d8069`. The kit checks baseline case identifiers, vectors, expected values and CU on every replay.

We wrote the Crust and Lean programs independently. The matched track follows the algebra and branch direction of Mycelium's [generator](https://github.com/useMycelium/mycelium-benchmarks/blob/d02fb48c52324bcb1117da4df01ad3aaf433ea6c/benchmarks/solana/build.py). Language syntax, account wrappers, validation and emitted instructions still differ. Our replay uses BigInt arithmetic for expected values and checks the published answers. [Frozen sources](implementations/) include a hash manifest in each directory.

The [two profiles](RESULTS.md) run separately against the same four other programs. The three published baselines use the release binaries as supplied. Crust uses `compiler.program_sbpf.compile_program`. Lean uses `lean-svm build` with and without `--certify`. [Pins](checksums/UPSTREAM_PINS.json) identify all tools. These runs compare the resulting programs under this contract. They cannot isolate the effect of a programming language alone.

## Cases and execution

- Each of 48 single-operation workloads gets the **same** 10,000 vectors. The first ten are fixed. For each index 10 through 9,999 hash the ASCII string `20261221/<index>` with SHA-256. Read four little-endian 32-bit words, reduce the first three modulo 10,000 and add one, then reduce the fourth modulo 10,001. Thus `x,y,z` are in 1…10,000 and `v` in 0…10,000. The pinned vector hash guards against drift.
- One program-owned, writable signer account starts with eight bytes of `ff`, 2,000,000 lamports and its executable flag clear. A 32-byte instruction contains four little-endian u64 values. A valid call must succeed and leave the expected u64 at offset zero with the same size, owner, lamports and executable flag.
- [Replay](scripts/replay.mjs) simulates legacy transactions in LiteSVM 1.6.4 with @solana/kit 8.7.0. Signature verification and transaction history are disabled. Each VM receives an excluded warmup. Valid cases rotate program order. Simulation keeps the original starting state for the next case.
- Each workload also tests eight invalid vectors and six malformed calls. Those cover zero for each positive argument, 10,001 for each argument, max u64 for x, short instruction data, missing account, read-only, unsigned, wrong owner and wrong data length. All 14 must fail with a custom error logged by the target program. A trap, other failure or successful return fails the run. The codes vary by implementation. No failed-call post-state is available from the simulator.
- One row in [track-c.csv](receipts/track-c.csv) covers all six configurations for one workload. Counts apply to each configuration. A positive Crust-minus-Rootbit delta means Crust used more CU. ELF sizes are whole-file bytes, including compiler-specific layout and metadata.

## Counting and replay receipts

The score is total metered compute units on valid calls divided by their count. Each workload has the same weight. An input win is the unique lowest CU for that vector on that workload. A workload win uses the lowest unrounded total for equal case counts. Ties are separate. Refusal cost is tracked separately. Percentiles use nearest rank. Percent differences use integer CU totals with Anza Rust as denominator. Rattlec refusal cost is exactly 21,777 / 672 = 32.40625 CU. Python and JavaScript can display that tie differently.

Observation files contain valid and invalid rows. Refusal files keep the research header `workload,case,x,y,z,v,arm,kind,code,cu,error`, including an empty final field on explicit refusals. Both use UTF-8, LF, a header and a final newline. SHA-256 covers the original bytes with no normalization. Within files, `root`, `rt`, `rs`, `crust`, `lean` denote Rootbit, Rattlec, Anza Rust, Crust and the selected Lean profile.

[The aggregator](scripts/summarize.py) checks coverage, outcomes and hashes before computing results. For full five-way runs it compares every measurement to the frozen receipts. The archived descriptive `label` and generated `samples_per_workload` metadata differ by design. The 10,000 samples are checked directly. The four-way matched smoke option has no separate golden leaderboard.

## ABI differences that affect cost

All programs check account count, signer, writability, owner, data size, instruction size and numeric bounds. Crust reads the duplicate marker, signer, writable and executable flags in one word. That additionally requires a non-duplicate, non-executable account. Those two conditions are fixed in the corpus. Other implementations read the signer and writable flags separately. Where Crust leaves the return register untouched, it relies on the VM starting it at zero. A successful test in this runtime cannot establish behavior on every loader or VM.

For `sum`, the combined read and omitted zeroing help explain 34 CU for Crust versus 37 for Rootbit. For matched `residual`, the Crust binary divides, multiplies and subtracts. Rootbit lowers the expression to a remainder instruction. These small programs magnify fixed entrypoint costs.

## What Lean checked

1. [Formula theorems](implementations/lean-matched/SolanaBenchMatchedProofs.lean) equate the 48 UInt64 expressions to natural-number specifications for every value in the stated domain. The specification is a human-readable transcription of the intended arithmetic. These theorems concern formulas only.
2. A separate `lean-svm certify … --so … --kernel-proof` checks a `CertifiedElf` theorem for each exact `--certify` ELF. Under [lean-svm's model and assumptions](https://github.com/aeyakovenko/lean-svm/blob/f2dc7945dbd2af8a30c18a4a1fa6e33911d49995/AUDIT.md), Lean success entails binary success with matching account memory and calls. Lean refusal precludes binary success. The build flag alone provides no such theorem.
3. No theorem here composes both steps into end-to-end Solana verification. The correctness of the intended account policy, exact error codes, CU costs, read bounds and equivalence to LiteSVM or a validator remain outside these claims. The default profile includes a further unchecked optimization pass. Its binaries have measured results only.

These synthetic programs provide no evidence about network latency, production DeFi, multi-account execution, CPIs, mainnet throughput, safety of unrelated programs or agent productivity.
